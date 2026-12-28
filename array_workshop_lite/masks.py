# SPDX-License-Identifier: GPL-3.0-or-later
"""Live exclusions using plain Geometry Nodes. No handlers, drivers, or mesh edits."""

import re
import uuid
from contextlib import contextmanager
from itertools import groupby

import bpy


class MaskError(Exception):
    pass


_ROLE = 'array_tools_role_v1'
_OWNER = 'array_tools_owner_v1'
_NUMBERS = 'array_tools_excluded_v1'
_MARKER = 'array_tools_attribute_v1'


# Only basic filters are shared with Array Workshop. Never rewrite a richer
# graph or discard its data, even when called from Python or a key binding.
_ADVANCED = (
    "array_tools_extracted_v1",
    "array_tools_base_array_v1",
    "array_tools_replace_count_v1",
    "array_tools_group_v1",
    "array_tools_grid_v1",
    "at_fit_to_plane_v1",
    "at_path_array_v1",
    "at_model_variations_v1",
    "at_surface_v1",
    "at_element_surface_v1",
)


def compatibility_issue(obj):
    if not obj or obj.type != 'MESH':
        return None
    if obj.get("array_tools_variations") or obj.get("array_tools_surfaces"):
        return "This object has saved model or surface settings. Select a plain Array"
    for m in obj.modifiers:
        if m.type != 'NODES' or not m.node_group:
            continue
        tree = m.node_group
        if any(key in tree for key in _ADVANCED) or tree.get(_ROLE, '') not in ('', 'MARK', 'FILTER'):
            return "This object uses additional array effects. Select a plain Array"
    return None


def role(m):
    if m.type == 'NODES' and m.node_group:
        return m.node_group.get(_ROLE, '')


def owner(m):
    return m.node_group.get(_OWNER) if role(m) else None


def parts(obj, mod):
    uid = mod.persistent_uid
    return [m for m in obj.modifiers if owner(m) == uid]


def intervals(values):
    for _, group in groupby(enumerate(sorted(values)), lambda p: p[1] - p[0]):
        lo = hi = next(group)[1]
        for _, hi in group:
            pass
        yield lo, hi


def display(values):
    return ', '.join(str(lo) if lo == hi else f'{lo}-{hi}' for lo, hi in intervals(values))


def ranges(text, max_index=None):
    """Normalize once, in space proportional to the typed intervals, not their length."""
    text = re.sub(r'\s*[-–—]\s*', '-', text.strip())
    pairs = []
    for part in re.split(r'[,;\s]+', text):
        if not part:
            continue
        if not re.fullmatch(r'[0-9]{1,9}(-[0-9]{1,9})?', part):
            raise MaskError("Use element numbers, e.g. 2, 4-6")
        ends = part.split('-')
        start, stop = int(ends[0]), int(ends[-1])
        if start < 1 or stop < start:
            raise MaskError("Numbers start at 1. Use ranges like 2-5")
        if max_index is not None and stop > max_index:
            raise MaskError(f"Element {stop} is outside 1-{max_index}")
        pairs.append((start, stop))
    result = []
    for lo, hi in sorted(pairs):
        if result and lo <= result[-1][1] + 1:
            prev, last = result[-1]
            result[-1] = (prev, max(last, hi))
        else:
            result.append((lo, hi))
    return result


def parse(text, max_index=None):
    pairs = ranges(text, max_index)
    if sum(hi - lo + 1 for lo, hi in pairs) > 1_000_000:
        raise MaskError("Use a total of 1,000,000 element numbers or fewer")
    result = set()
    for lo, hi in pairs:
        result.update(range(lo, hi + 1))
    return result


def summary(obj, mod):
    if mod:
        for helper in parts(obj, mod):
            if role(helper) == 'FILTER':
                return helper.node_group.get(_NUMBERS, '')
    return ''


def excluded(obj, mod):
    return parse(summary(obj, mod))


def validate(obj, mod):
    """Check that the tag/filter modifiers still bracket the correct Array."""
    helpers = parts(obj, mod)
    if not helpers:
        return
    mods = list(obj.modifiers)
    idx = mods.index(mod)
    filters = [m for m in helpers if role(m) == 'FILTER']
    marks = [m for m in helpers if role(m) == 'MARK']
    valid = len(filters) == 1 and mods.index(filters[0]) == idx + 1
    if valid:
        key = filters[0].node_group.get(_MARKER)
        if key:
            valid = (
                len(marks) == 1 and mods.index(marks[0]) == idx - 1 and marks[0].node_group.get(_MARKER) == key
            )
        else:
            valid = not marks and mod.type == 'NODES'
    if not valid:
        raise MaskError("Helper stack changed. Use Restore All to reset it")
    if any(not m.show_viewport for m in helpers):
        raise MaskError("Enable the AT modifiers or use Restore All")


def _new_group(name, mod, role_name, marker):
    graph = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    try:
        graph[_ROLE] = role_name
        graph[_OWNER] = mod.persistent_uid
        graph[_MARKER] = marker
        graph.is_modifier = True
        graph.interface.new_socket(name="Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
        graph.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
        return graph
    except Exception:
        bpy.data.node_groups.remove(graph)
        raise


def _node(g, kind, x, y, **settings):
    n = g.nodes.new(kind)
    for k, v in settings.items():
        setattr(n, k, v)
    n.location = x, y
    return n


def _compare(g, source, op, number, x, y):
    cmp = _node(g, 'FunctionNodeCompare', x, y, data_type='INT', operation=op)
    # Compare exposes a separate pair of inputs for every data type.
    a, b = [s for s in cmp.inputs if s.enabled and s.type == 'INT']
    g.links.new(source, a)
    b.default_value = number
    return cmp.outputs[0]


def _logic(g, op, a, b, x, y):
    n = _node(g, 'FunctionNodeBooleanMath', x, y, operation=op)
    g.links.new(a, n.inputs[0])
    g.links.new(b, n.inputs[1])
    return n.outputs[0]


def tag_first(g, geo, key, x, y):
    idx = _node(g, 'GeometryNodeInputIndex', x, y - 230)
    first = _compare(g, idx.outputs[0], 'EQUAL', 0, x + 205, y - 230)
    write = _node(g, 'GeometryNodeStoreNamedAttribute', x + 450, y, domain='POINT', data_type='INT')
    write.inputs['Name'].default_value = key
    g.links.new(geo, write.inputs['Geometry'])
    g.links.new(first, write.inputs['Value'])
    return write.outputs['Geometry']


def _mark(g, key):
    # The first vertex stays identifiable even on a multi-part input.
    src = _node(g, 'NodeGroupInput', -520, 230)
    marked = tag_first(g, src.outputs[0], key, -520, 230)
    dst = _node(g, 'NodeGroupOutput', 185, 230)
    g.links.new(marked, dst.inputs[0])


def _matches(g, idx, ranges, shift, y):
    # A range takes only two comparisons, including after Count changes.
    # Combine separate intervals in a balanced tree.
    level = []
    for lo, hi in ranges:
        if lo == hi:
            match = _compare(g, idx, 'EQUAL', lo - shift, 0, y)
            y -= 190
        else:
            a = _compare(g, idx, 'GREATER_EQUAL', lo - shift, -190, y)
            b = _compare(g, idx, 'LESS_EQUAL', hi - shift, -190, y - 190)
            match = _logic(g, 'AND', a, b, 0, y - 95)
            y -= 390
        level.append(match)
    x = 200
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            a = level[i]
            if i + 1 == len(level):
                nxt.append(a)
            else:
                b = level[i + 1]
                pos = (a.node.location.y + b.node.location.y) * 0.5
                nxt.append(_logic(g, 'OR', a, b, x, pos))
        level = nxt
        x += 190
    return level[0], x, y


def _filter(g, key, values, nodes_array):
    g[_NUMBERS] = display(values)
    ranges = list(intervals(values))
    src = _node(g, 'NodeGroupInput', -1020, 340)
    geom = src.outputs[0]
    if nodes_array:
        sep = _node(g, 'GeometryNodeSeparateComponents', -790, 340)
        g.links.new(geom, sep.inputs[0])
        geom = sep.outputs['Mesh']
    name = _node(g, 'GeometryNodeInputNamedAttribute', -830, 0, data_type='INT')
    name.inputs['Name'].default_value = key or 'instance_index'
    index = name.outputs['Attribute']
    if key:
        accum = _node(g, 'GeometryNodeAccumulateField', -570, 0, data_type='INT', domain='POINT')
        g.links.new(index, accum.inputs['Value'])
        index = accum.outputs['Leading']
    x = 340
    if ranges:
        test, x, y = _matches(g, index, ranges, 0 if key else 1, 0)
        # A missing marker (e.g. user disabled a helper) must be a pass-through.
        match = _logic(g, 'AND', test, name.outputs['Exists'], x, 0)
        delete = _node(g, 'GeometryNodeDeleteGeometry', x + 205, 340, domain='POINT', mode='ALL')
        g.links.new(geom, delete.inputs['Geometry'])
        g.links.new(match, delete.inputs['Selection'])
        geom = delete.outputs[0]
        if nodes_array:
            # Keep unrealized instances as instances. Users may switch Realize
            # on or off later, so both branches must remain live in the scene.
            idx = _node(g, 'GeometryNodeInputIndex', -500, y - 250)
            test, _, _ = _matches(g, idx.outputs[0], ranges, 1, y - 250)
            inst = _node(g, 'GeometryNodeDeleteGeometry', x + 205, y - 30, domain='INSTANCE')
            g.links.new(sep.outputs['Instances'], inst.inputs['Geometry'])
            g.links.new(test, inst.inputs['Selection'])
            join = _node(g, 'GeometryNodeJoinGeometry', x + 420, 340)
            g.links.new(geom, join.inputs[0])
            g.links.new(inst.outputs[0], join.inputs[0])
            geom = join.outputs[0]
            x += 210
    if key:
        clean = _node(g, 'GeometryNodeRemoveAttribute', x + 415, 340)
        g.links.new(geom, clean.inputs['Geometry'])
        clean.inputs['Name'].default_value = key
        geom = clean.outputs[0]
        x += 210
    dst = _node(g, 'NodeGroupOutput', x + 620, 340)
    g.links.new(geom, dst.inputs[0])


def _discard(group):
    if group and not group.users and not group.library and group.get(_ROLE):
        bpy.data.node_groups.remove(group)


def remove(obj, mod=None, *, extras=None):
    helpers = parts(obj, mod) if extras is None else extras
    for m in reversed(helpers):
        group = m.node_group
        obj.modifiers.remove(m)
        _discard(group)


def _attach(obj, name, group, index, added):
    m = obj.modifiers.new(name, 'NODES')
    if not m:
        raise MaskError("Cannot add a Geometry Nodes modifier to this object")
    added.append(m)
    m.node_group = group
    m.show_expanded = False
    old = obj.modifiers.find(m.name)
    if old != index:
        obj.modifiers.move(old, index)
    if obj.modifiers.find(m.name) != index:
        raise MaskError("Could not place the helper beside the Array")
    return m


@contextmanager
def recover(obj, mod):
    """Repair only this Array's helper pair. Restore the old layout on failure."""
    from . import safety

    helpers = parts(obj, mod)
    filters = [h for h in helpers if role(h) == 'FILTER']
    marks = [h for h in helpers if role(h) == 'MARK']
    if not filters:
        yield
        return
    if len(filters) != 1 or len(marks) > 1:
        raise MaskError("Duplicate Array helpers. Check the modifier stack")
    filt = filters[0]
    key = filt.node_group.get(_MARKER)
    if marks and (not key or marks[0].node_group.get(_MARKER) != key):
        raise MaskError("Array helper IDs do not match. Check the modifier stack")
    stack = list(obj.modifiers)
    flags = [(h, h.show_viewport) for h in helpers]
    active = obj.modifiers.active
    created, tree = [], None
    try:
        # Move the filter first. Moving the marker next keeps the pair together.
        start = obj.modifiers.find(filt.name)
        index = obj.modifiers.find(mod.name)
        dest = index + int(start > index)
        if start != dest:
            obj.modifiers.move(start, dest)
        if key and not marks:
            tree = _new_group('AT · Copy Index', mod, 'MARK', key)
            _mark(tree, key)
            _attach(obj, 'AT · Copy Index', tree, obj.modifiers.find(mod.name), created)
        if marks:
            start = obj.modifiers.find(marks[0].name)
            index = obj.modifiers.find(mod.name)
            dest = index - int(start < index)
            if start != dest:
                obj.modifiers.move(start, dest)
        for helper in helpers:
            if not helper.show_viewport:
                helper.show_viewport = True
        validate(obj, mod)
        yield
    except Exception:
        for helper in created:
            obj.modifiers.remove(helper)
        if tree:
            safety.cleanup(_discard, tree)
        for index, old in enumerate(stack):
            pos = obj.modifiers.find(old.name)
            if pos != index:
                obj.modifiers.move(pos, index)
        for helper, visible in flags:
            helper.show_viewport = visible
        if active:
            obj.modifiers.active = active
        raise


def marker_key(obj, mod):
    for h in parts(obj, mod):
        if role(h) == 'FILTER':
            return h.node_group.get(_MARKER, '')
    above = list(obj.modifiers)[: obj.modifiers.find(mod.name)]
    need = (
        mod.type == 'ARRAY'
        or 'instance_index' in obj.data.attributes
        or any(a.type == 'NODES' and not role(a) for a in above)
    )
    return 'at_start_' + uuid.uuid4().hex[:16] if need else ''


def write(obj, mod, values):
    """Replace only this object's filter. Never edit a shared node group."""
    from . import safety

    issue = compatibility_issue(obj)
    if issue:
        raise MaskError(issue)
    if not values:
        remove(obj, mod)
        obj.update_tag()
        return
    validate(obj, mod)
    old = next((h for h in parts(obj, mod) if role(h) == 'FILTER'), None)
    key = marker_key(obj, mod)
    created, added = [], []
    active = obj.modifiers.active
    previous = old.node_group if old is not None else None
    try:
        title = 'AT · Exclude'
        new = _new_group(title, mod, 'FILTER', key)
        created.append(new)
        _filter(new, key, values, mod.type == 'NODES')
        if old is not None:
            old.node_group = new
        else:
            if key:
                mark = _new_group('AT · Copy Index', mod, 'MARK', key)
                created.append(mark)
                _mark(mark, key)
                _attach(obj, 'AT · Copy Index', mark, obj.modifiers.find(mod.name), added)
            _attach(obj, title, new, obj.modifiers.find(mod.name) + 1, added)
        validate(obj, mod)
        obj.modifiers.active = mod
        obj.update_tag()
    except Exception:
        if old is not None and old.node_group != previous:
            old.node_group = previous
        for helper in reversed(added):
            obj.modifiers.remove(helper)
        if active and obj.modifiers.active != active:
            obj.modifiers.active = active
        for group in created:
            safety.cleanup(_discard, group)
        raise
    if previous is not None:
        safety.cleanup(_discard, previous)
