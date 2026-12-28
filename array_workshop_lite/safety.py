# SPDX-License-Identifier: GPL-3.0-or-later
"""Guards for destructive edits. Keep the original data until the commit point."""

import traceback
import bpy
from . import engine as E


def editable_mesh(obj):
    return bool(obj and obj.type == 'MESH' and obj.is_editable and not obj.library and not obj.override_library)


def can_edit_active(context):
    if getattr(context, 'mode', None) != 'OBJECT':
        return False
    obj = getattr(context, 'active_object', None)
    return editable_mesh(obj) and obj.select_get()


def available(context, obj):
    return context.view_layer.objects.get(obj.name) == obj


def check(context, objects):
    """Run on execution only, never on every redraw."""
    for obj in objects:
        if not obj or obj.library or obj.override_library or not obj.is_editable:
            raise E.SplitError("Use local editable objects")
        if not available(context, obj):
            raise E.SplitError(f"Enable the collection containing '{obj.name}' in the current View Layer")
        if any(s != context.scene for s in obj.users_scene):
            raise E.SplitError(f"'{obj.name}' is shared by multiple scenes. Make a separate copy first")


def cleanup(fn, *args, **kwargs):
    """A failure while purging unused data must not cancel an already committed edit."""
    try:
        fn(*args, **kwargs)
        return True
    except Exception:
        traceback.print_exc()
        return False


def discard_mesh(mesh):
    if mesh and not mesh.users and not mesh.library:
        bpy.data.meshes.remove(mesh)


def _local_space(context):
    space = context.space_data
    return space if space and space.type == 'VIEW_3D' and space.local_view else None


class _State:
    """Save channels rather than decomposing TRS on rollback (signed scale, deltas)."""

    def __init__(self, obj, space):
        self.obj = obj
        self.name = obj.name
        self.parent = obj.parent
        self.inverse = obj.matrix_parent_inverse.copy()
        rotation = {'QUATERNION': 'rotation_quaternion', 'AXIS_ANGLE': 'rotation_axis_angle'}.get(
            obj.rotation_mode, 'rotation_euler'
        )
        self.channels = {key: tuple(getattr(obj, key)) for key in ('location', rotation, 'scale')}
        self.flags = (obj.hide_viewport, obj.hide_render, obj.hide_get())
        self.local = obj.local_view_get(space) if space else None
        self.mods = {m.persistent_uid for m in obj.modifiers}
        self.active = obj.modifiers.active.persistent_uid if obj.modifiers.active else None

    def restore(self, space):
        obj = self.obj
        for mod in reversed(list(obj.modifiers)):
            if mod.persistent_uid not in self.mods:
                obj.modifiers.remove(mod)
        active = next((m for m in obj.modifiers if m.persistent_uid == self.active), None)
        if active and obj.modifiers.active != active:
            obj.modifiers.active = active
        if obj.name != self.name:
            obj.name = self.name
        if obj.parent != self.parent:
            obj.parent = self.parent
        if obj.matrix_parent_inverse != self.inverse:
            obj.matrix_parent_inverse = self.inverse
        for key, value in self.channels.items():
            if tuple(getattr(obj, key)) != value:
                setattr(obj, key, value)
        viewport, render, hidden = self.flags
        if obj.hide_viewport != viewport:
            obj.hide_viewport = viewport
        if obj.hide_render != render:
            obj.hide_render = render
        if obj.hide_get() != hidden:
            obj.hide_set(hidden)
        if space and obj.local_view_get(space) != self.local:
            obj.local_view_set(space, self.local)
        if {m.persistent_uid for m in obj.modifiers} != self.mods:
            raise RuntimeError(f"Could not restore all modifiers of {obj.name}")


class Guard:
    def __init__(self, context, objects):
        self.context = context
        self.space = _local_space(context)
        self.active = context.view_layer.objects.active
        self.selected = set(context.selected_objects)
        self.states = {obj: _State(obj, self.space) for obj in objects}

    def rollback(self, objects=(), meshes=()):
        # Attempt every restoration even if Blender refuses one of them.
        ok = True
        for state in self.states.values():
            ok &= cleanup(state.restore, self.space)
        for obj in reversed(objects):
            ok &= cleanup(bpy.data.objects.remove, obj, do_unlink=True)
        for mesh in meshes:
            ok &= cleanup(discard_mesh, mesh)
        ok &= cleanup(self._restore_context)
        if not ok:
            raise E.SplitError("Incomplete rollback. Check the scene before saving. See the system console")

    def _restore_context(self):
        ctx = self.context
        ctx.view_layer.update()
        for obj in set(ctx.selected_objects) - self.selected:
            obj.select_set(False)
        for obj in self.selected:
            if available(ctx, obj):
                obj.select_set(True)
        ctx.view_layer.objects.active = self.active
