# SPDX-License-Identifier: GPL-3.0-or-later
"""Viewport hit testing and the reversible selection for the active pick operation."""

import bpy
from bpy_extras import view3d_utils
from mathutils.bvhtree import BVHTree

from . import engine, masks


def _mesh_before(context, obj, mod):
    """Snapshot one copy, with any local modifiers above the Array evaluated."""
    probe = obj.copy()
    try:
        index = obj.modifiers.find(mod.name)
        for m in reversed(list(probe.modifiers)[index:]):
            probe.modifiers.remove(m)
        context.scene.collection.objects.link(probe)
        graph = context.evaluated_depsgraph_get()
        evaluated = probe.evaluated_get(graph)
        mesh = evaluated.data
        if not mesh.vertices:
            raise masks.MaskError("No mesh found before this Array")
        mesh.calc_loop_triangles()
        points = [v.co.copy() for v in mesh.vertices]
        faces = [tuple(t.vertices) for t in mesh.loop_triangles]
        if not faces:
            raise masks.MaskError("Use Numbers to edit an Array without faces")
        return points, faces
    finally:
        bpy.data.objects.remove(probe, do_unlink=True)


class HitMap:
    """One raycast tree for the source mesh, shared by every array position."""

    def __init__(self, context, obj, mod, allowed=None):
        context.view_layer.update()
        local = engine.matrices(context, obj, mod, minimum=1)
        world = obj.evaluated_get(context.evaluated_depsgraph_get()).matrix_world.copy()
        self.frames = [world @ m for m in local]
        self.allowed = allowed
        self.inverses = []
        for m in self.frames:
            try:
                self.inverses.append(m.inverted())
            except ValueError:
                self.inverses.append(None)
        self.targets = [(i, f, inv) for i, (f, inv) in enumerate(zip(self.frames, self.inverses), 1)]
        self.points, self.tris = _mesh_before(context, obj, mod)
        self.tree = BVHTree.FromPolygons(self.points, self.tris, all_triangles=True)

        self.bounds = None
        if len(self.targets) >= 512:
            from .pick_index import Bounds

            self.bounds = Bounds(self.targets, self.points)

    def hit(self, origin, ray):
        nearest = None
        best = float('inf')
        targets = self.targets
        if self.bounds is not None:
            targets = (self.targets[i] for i in self.bounds.candidates(origin, ray))
        for number, frame, inverse in targets:
            if inverse is None:
                continue
            if self.allowed is not None and number not in self.allowed:
                continue
            local_ray = (inverse.to_3x3() @ ray).normalized()
            point, _, _, _ = self.tree.ray_cast(inverse @ origin, local_ray)
            if point is None:
                continue
            # Local hit distances are not comparable with nonuniform scaling.
            distance = (frame @ point - origin).dot(ray)
            if 0 <= distance < best:
                best = distance
                nearest = number
        return nearest

    def mouse(self, context, region, mouse):
        # The operator starts in the N-panel (region type UI). Resolve the
        # actual WINDOW region under the pointer, also in quad view.
        with context.temp_override(area=context.area, region=region):
            rv = context.region_data or context.space_data.region_3d
        if not rv:
            return None
        xy = (mouse[0] - region.x, mouse[1] - region.y)
        ray = view3d_utils.region_2d_to_vector_3d(region, rv, xy)
        origin = view3d_utils.region_2d_to_origin_3d(region, rv, xy)
        return self.hit(origin, ray)


class Changes:
    def __init__(self, excluded, restoring=False):
        self.restoring = restoring
        self.original = set(excluded)
        self.allowed = self.original if restoring else None
        self.before = set() if restoring else self.original.copy()
        self.after = self.before.copy()
        self.last = None
        self.history = []

    def toggle(self, number, extend=False):
        if not number or (self.restoring and number not in self.allowed):
            return
        prev = self.last
        if extend and prev:
            a, b = sorted((prev, number))
            group = set(range(a, b + 1))
            if self.restoring:
                group.intersection_update(self.allowed)
            hide = prev in self.after
        else:
            group = {number}
            hide = number not in self.after
        change = (group - self.after) if hide else (group & self.after)
        self.after ^= change
        self.history.append((prev, change))
        self.last = number

    def undo(self):
        if self.history:
            self.last, change = self.history.pop()
            self.after ^= change


def _window_at(area, xy):
    x, y = xy
    window = None
    for r in area.regions:
        if r.width < 2 or r.height < 2:
            continue
        if r.x <= x < r.x + r.width and r.y <= y < r.y + r.height:
            if r.type == 'WINDOW':
                window = r
            if r.type in {'UI', 'TOOLS', 'HEADER', 'TOOL_HEADER', 'ASSET_SHELF'}:
                return None
    return window
