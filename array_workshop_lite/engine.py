# SPDX-License-Identifier: GPL-3.0-or-later
"""Split visible copies as complete objects, preserving disconnected mesh islands."""

import math
import re

import bpy
from . import node_inputs, safety, masks
from mathutils import Matrix, Vector


class SplitError(Exception):
    """The source cannot be split faithfully into copies of one object."""


class LargeArray(Exception):
    """The caller should confirm the number of objects before generating them."""


# The bundled Array group has the same core socket identifiers in Blender
# 5.0-5.3, even in translated UIs and after renaming modifiers/node groups.
# Do not identify arbitrary Geometry Nodes groups by the word "Array".
_SIGNATURE = {
    'Socket_0': 'Geometry',
    'Socket_7': 'Geometry',
    'Socket_2': 'Menu',
    'Socket_5': 'Int',
    'Socket_6': 'Float',
    'Socket_14': 'Menu',
    'Socket_24': 'Object',
    'Socket_27': 'Object',
    'Socket_31': 'Bool',
    'Socket_33': 'Menu',
    'Socket_38': 'Bool',
    'Socket_42': 'Vector',
    'Socket_45': 'Vector',
    'Socket_18': 'Int',
}
_LOCAL = {'BEVEL', 'WEIGHTED_NORMAL', 'TRIANGULATE', 'SUBSURF', 'EDGE_SPLIT', 'SOLIDIFY', 'SMOOTH'}


def is_array(m):
    if m.type == 'ARRAY':
        return True
    if m.type != 'NODES' or bpy.app.version < (5, 0) or not m.node_group:
        return False
    items = m.node_group.interface.items_tree
    if len(items) < len(_SIGNATURE):
        return False
    types = {s.identifier: s.socket_type for s in items if s.item_type == 'SOCKET'}
    return all(types.get(k) == 'NodeSocket' + t for k, t in _SIGNATURE.items())


def node_value(m, number):
    key = f'Socket_{number}'
    try:
        return node_inputs.read(m, key)
    except (AttributeError, KeyError, TypeError, ValueError):
        raise SplitError("Unrecognized Array inputs") from None


def _instances_only(m):
    node_inputs.write(m, 'Socket_38', False)
    m.id_data.update_tag()


def arrays(obj):
    if not obj or obj.type != 'MESH':
        return []
    return [m for m in obj.modifiers if is_array(m)]


def target(obj, options, name=''):
    if name:
        return next((m for m in options if m.name == name), None)
    if not options:
        return None
    active = obj.modifiers.active
    if active in options:
        return active
    if active and masks.role(active):
        match = next((m for m in options if m.persistent_uid == masks.owner(active)), None)
        if match:
            return match
    return next((m for m in reversed(options) if m.show_viewport), options[-1])


def realized(m):
    return node_value(m, 38)


def merged(m):
    return m.use_merge_vertices if m.type == 'ARRAY' else node_value(m, 31)


def kind(m):
    if m.type == 'ARRAY':
        return "Array (Legacy)" if bpy.app.version >= (5, 0) else "Array"
    return "Array (Geometry Nodes)"


def _external(m):
    if m.type == 'ARRAY':
        return (m.use_object_offset and m.offset_object) or m.start_cap or m.end_cap
    shape = node_value(m, 2)
    return shape in (2, 'Curve') or (shape in (3, 'Transform') and node_value(m, 25) in (1, 'Object'))


def problem(context, obj, mod, options):
    """Cheap, read-only UI checks. Never evaluate geometry here."""
    if context.mode != 'OBJECT':
        return "Switch to Object Mode"
    if not obj or obj.type != 'MESH' or not obj.select_get():
        return "Select a mesh with an Array"
    if obj.library or obj.override_library or obj.is_instancer or not obj.is_editable:
        return "Select a local mesh"
    issue = masks.compatibility_issue(obj)
    if issue:
        return issue
    if not mod:
        return "Select an Array modifier" if options else "Add an Array modifier"
    if not mod.show_viewport:
        return "Enable Array in viewport"
    if not mod.show_render or any(not h.show_render for h in masks.parts(obj, mod)):
        return "Enable rendering for this Array and its AT modifiers before Split"
    if obj.constraints or obj.animation_data:
        return "Use a static object"
    if obj.rigid_body or obj.particle_systems:
        return "Physics not supported"
    if mod.type == 'ARRAY':
        if mod.fit_type == 'FIXED_COUNT' and mod.count < 2:
            return "Set Count to 2 or more"
        if mod.use_merge_vertices:
            return "Turn off Merge"
        if mod.start_cap or mod.end_cap:
            return "Remove Start and End Caps"
        if mod.offset_u or mod.offset_v:
            return "Set UV offsets to zero"
    elif merged(mod):
        return "Turn off Merge"
    try:
        for array in options:
            masks.validate(obj, array)
    except masks.MaskError as exc:
        return str(exc)
    after = False
    for other in obj.modifiers:
        if other == mod:
            after = True
            continue
        if not (other.show_viewport or other.show_render):
            continue
        if masks.role(other) and any(m.persistent_uid == masks.owner(other) for m in options):
            continue
        if other in options:
            if _external(other):
                return "Split the Array with an external reference first"
            if other.type == 'NODES' and not realized(other):
                return "Enable Realize Instances on the other Array"
            if after and (not other.show_viewport or merged(other)):
                return "Split the last Array first"
            continue
        if other.type == 'MIRROR':
            if other.mirror_object:
                return "Mirror Object is not supported"
            if after:
                return "Mirror must be above the selected Array"
            continue
        if other.type not in _LOCAL:
            return f"Unsupported modifier: {other.name}"
    return None


def _measure(context, source, mod):
    if mod.fit_type == 'FIXED_COUNT' and not mod.use_relative_offset:
        return mod.count, Vector((0, 0, 0))
    probe = source.copy()
    try:
        idx = source.modifiers.find(mod.name)
        for other in list(probe.modifiers)[idx + 1 :]:
            probe.modifiers.remove(other)
        array = probe.modifiers[idx]
        array.show_viewport = False
        context.scene.collection.objects.link(probe)
        base = probe.evaluated_get(context.evaluated_depsgraph_get())
        size = Vector(base.bound_box[6]) - Vector(base.bound_box[0])
        verts = len(base.data.vertices)
        if not verts:
            raise SplitError("The mesh entering Array has no vertices")
        count = mod.count
        if mod.fit_type != 'FIXED_COUNT':
            array.show_viewport = True
            full = probe.evaluated_get(context.evaluated_depsgraph_get())
            count, rest = divmod(len(full.data.vertices), verts)
            if rest:
                raise SplitError("Cannot determine the number of copies")
        return count, size
    finally:
        bpy.data.objects.remove(probe, do_unlink=True)


def _step(context, source, mod, size):
    offset = Vector((0, 0, 0))
    if mod.use_constant_offset:
        offset += mod.constant_offset_displace
    if mod.use_relative_offset:
        offset += Vector([v * s for v, s in zip(mod.relative_offset_displace, size)])
    transform = Matrix.Translation(offset)
    if mod.use_object_offset and mod.offset_object:
        graph = context.evaluated_depsgraph_get()
        world = source.evaluated_get(graph).matrix_world
        ref = mod.offset_object.evaluated_get(graph).matrix_world
        try:
            transform = transform @ (world.inverted() @ ref)
        except ValueError:
            raise SplitError("Object Offset requires a nonzero scale") from None
    return transform


def _count(n, confirm, minimum=2):
    if n < minimum:
        raise SplitError("Array produces fewer than two objects")
    if confirm and n > 250:
        raise LargeArray(n)


def _node_matrices(context, source, mod, confirm, minimum, *, count_only=False):
    # Evaluate Blender's own line, circle, curve, transform, alignment and
    # randomization logic. Only switch off realization on a disposable object.
    # A matrix maps the input mesh's LOCAL origin to the per-copy origin.
    probe = source.copy()
    try:
        idx = source.modifiers.find(mod.name)
        for other in list(probe.modifiers)[idx + 1 :]:
            probe.modifiers.remove(other)
        _instances_only(probe.modifiers[idx])
        context.scene.collection.objects.link(probe)
        graph = context.evaluated_depsgraph_get()
        evaluated = probe.evaluated_get(graph)
        geom = evaluated.evaluated_geometry()
        cloud = geom.instances_pointcloud()
        if cloud is None:
            raise SplitError("No instances found. Check Count, Merge and Curve Object")
        _count(len(cloud.points), confirm, minimum)
        refs = geom.instance_references()
        if (
            len(refs) != 1
            or refs[0].mesh is None
            or not refs[0].mesh.vertices
            or (geom.mesh is not None and geom.mesh.vertices)
        ):
            raise SplitError("Expected copies of one mesh from the built-in Array")
        attr = cloud.attributes.get("instance_transform")
        if not attr or len(attr.data) != len(cloud.points):
            raise SplitError("Blender did not provide all instance transforms")
        if count_only:
            return len(cloud.points)
        # Never retain evaluated references after deleting the probe.
        return [v.value.copy() for v in attr.data]
    finally:
        bpy.data.objects.remove(probe, do_unlink=True)


def matrices(context, obj, mod, confirm=False, minimum=2):
    if mod.type == 'NODES':
        return _node_matrices(context, obj, mod, confirm, minimum)
    count, size = _measure(context, obj, mod)
    _count(count, confirm, minimum)
    step = _step(context, obj, mod, size)
    if not (mod.use_object_offset and mod.offset_object):
        return [Matrix.Translation(step.translation * i) for i in range(count)]
    result = [Matrix.Identity(4)]
    for _ in range(1, count):
        result.append(step @ result[-1])
    return result


def _close(a, b):
    return all(
        math.isclose(x, y, abs_tol=0.00001, rel_tol=0.00001) for ra, rb in zip(a, b) for x, y in zip(ra, rb)
    )


def _translate(m):
    return m.to_3x3() == Matrix.Identity(3)


def _check_following(context, obj, mod, transforms, options):
    later = [
        m for m in list(obj.modifiers)[obj.modifiers.find(mod.name) + 1 :] if m.show_viewport or m.show_render
    ]
    if not later:
        return
    if any(m.type in {'SOLIDIFY', 'BEVEL'} for m in later):
        if any(abs(axis.length - 1) > 1e-5 for mat in transforms for axis in mat.to_3x3().col):
            raise SplitError("Move Bevel or Solidify above an Array that changes scale")
    following = [m for m in later if m in options]
    if not following:
        return
    # A later relative Array can change its step if the selected Array
    # disappears. Allow rows or columns of regular grids only if unchanged.
    msg = "This would change the layout. Split the last Array first"
    if not all(_translate(t) for t in transforms):
        raise SplitError(msg)
    without = obj.copy()
    try:
        masks.remove(without, without.modifiers[mod.name])
        without.modifiers.remove(without.modifiers[mod.name])
        context.scene.collection.objects.link(without)
        context.view_layer.update()
        for other in following:
            before = matrices(context, obj, other)
            after = matrices(context, without, without.modifiers[other.name])
            if len(before) != len(after) or not all(
                _translate(a) and _translate(b) and _close(a, b) for a, b in zip(before, after)
            ):
                raise SplitError(msg)
    finally:
        bpy.data.objects.remove(without, do_unlink=True)


def name_parts(pattern, original):
    token = list(re.finditer(r'#+', pattern))
    if len(token) != 1:
        raise SplitError("Use one number block, e.g. Prop_##")
    match = token[0]
    prefix = pattern[: match.start()].replace('{name}', original)
    suffix = pattern[match.end() :].replace('{name}', original)
    return prefix, len(match.group()), suffix


def format_name(parts, number):
    prefix, width, suffix = parts
    return prefix + str(number).zfill(width) + suffix


def _names(pattern, start, source, keep, count):
    if pattern is None:
        return None
    parts = name_parts(pattern, source.name)
    maximum = bpy.types.ID.bl_rna.properties['name'].length_max - 1
    names = []
    for i in range(count):
        label = format_name(parts, start + i)
        if len(label.encode('utf-8')) > maximum:
            raise SplitError(f"Object name too long (max {maximum} bytes)")
        current = bpy.data.objects.get(label)
        if current and not (current == source and not keep and i == 0):
            raise SplitError(f"'{label}' already exists. Change the pattern or Start")
        names.append(label)
    return names


def _place(obj, basis, local):
    if _translate(local):
        # Preserve signs of scale, parent inverse, deltas and Euler angles.
        obj.location += basis.to_3x3() @ local.translation
    else:
        obj.matrix_basis = basis @ local
    if not _close(obj.matrix_basis, basis @ local):
        raise SplitError("Cannot represent shear. Check non-uniform scale and rotation")


def _finish_element(obj, mod):
    # All data-dependent work has already succeeded before we remove the
    # actual source Array. Only discard orphaned helper trees owned by us.
    helpers = masks.parts(obj, mod)
    trees = {m.node_group for m in helpers}
    for helper in reversed(helpers):
        obj.modifiers.remove(helper)
    obj.modifiers.remove(mod)
    for tree in trees:
        safety.cleanup(masks._discard, tree)


def _make_objects(context, source, mod, transforms, linked, keep, names):
    collections = tuple(c for c in source.users_collection if c.is_editable)
    if not collections:
        raise SplitError("No writable collection for the new objects")
    basis = source.matrix_basis.copy()
    guard = safety.Guard(context, [source])
    moved = not keep and transforms[0] != Matrix.Identity(4)
    if moved:
        if source.children:
            raise SplitError("Enable Keep Original to leave child objects in place")
        trial = source.copy()
        try:
            _place(trial, basis, transforms[0])
        finally:
            bpy.data.objects.remove(trial, do_unlink=True)

    copies = []
    meshes = []
    space = context.space_data
    local_view = space and space.type == 'VIEW_3D' and space.local_view
    try:
        # Keep Original isolates the backup even from Linked mesh edits.
        shared = source.data if not keep else None
        for i in range(0 if keep else 1, len(transforms)):
            obj = source.copy()
            copies.append(obj)
            _finish_element(obj, obj.modifiers[mod.name])
            if not linked or shared is None:
                shared = source.data.copy()
                meshes.append(shared)
            obj.data = shared
            if names:
                obj.name = names[i]
                if obj.name != names[i]:
                    raise SplitError(f"Blender could not assign '{names[i]}'")
            _place(obj, basis, transforms[i])
            for collection in collections:
                collection.objects.link(obj)
            if local_view:
                obj.local_view_set(space, True)

        context.view_layer.update()
        for obj in copies:
            obj.select_set(True)
        if keep:
            context.view_layer.objects.active = copies[0]
            source.select_set(False)
            source.hide_render = True
            source.hide_set(True)
        else:
            # Commit only after every generated object is valid.
            if names:
                source.name = names[0]
                if source.name != names[0]:
                    raise SplitError(f"Blender could not assign '{names[0]}'")
            if moved:
                _place(source, basis, transforms[0])
            _finish_element(source, mod)
    except Exception:
        guard.rollback(copies, meshes)
        raise


def split(context, linked, keep=False, pattern=None, start=1, name='', confirm=False):
    obj = context.active_object
    options = arrays(obj)
    mod = target(obj, options, name)
    message = problem(context, obj, mod, options)
    if message:
        raise SplitError(message)
    safety.check(context, [obj])
    if not obj.data.vertices:
        raise SplitError("Select a mesh with vertices")
    context.view_layer.update()
    hidden = masks.excluded(obj, mod)
    try:
        transforms = matrices(context, obj, mod, confirm)
    except LargeArray as exc:
        n = exc.args[0]
        visible = n - sum(1 for i in hidden if i <= n)
        if visible > 250:
            new_count = visible - int(not keep)
            if new_count > 250:
                raise LargeArray(new_count) from None
        transforms = matrices(context, obj, mod)
    slots = [i for i in range(1, len(transforms) + 1) if i not in hidden]
    if hidden:
        transforms = [transforms[i - 1] for i in slots]
        if not transforms:
            raise SplitError("All elements are excluded. Restore some elements first")
    if any(not math.isfinite(x) for m in transforms for row in m for x in row):
        raise SplitError("The array produced an invalid transform")
    names = _names(pattern, start, obj, keep, len(transforms))
    _check_following(context, obj, mod, transforms, options)
    _make_objects(context, obj, mod, transforms, linked, keep, names)
    return len(transforms)
