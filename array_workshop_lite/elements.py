# SPDX-License-Identifier: GPL-3.0-or-later
"""Element numbering is one-based. Picking is a preview until the user applies it."""

import traceback

import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from .picking import Changes, HitMap, _window_at
from .preview import Overlay

from . import engine, masks, safety


def _source(context, requested=''):
    obj = context.active_object
    opts = engine.arrays(obj)
    return obj, opts, engine.target(obj, opts, requested)


def _problem(context, obj, mod, restore=False):
    if context.mode != 'OBJECT':
        return 'Switch to Object Mode'
    if not obj or obj.type != 'MESH' or not obj.select_get():
        return 'Select a mesh with an Array'
    if not obj.is_editable or obj.override_library or obj.library:
        return 'Select a local mesh'
    issue = masks.compatibility_issue(obj)
    if issue:
        return issue
    if not mod:
        return 'Select an Array modifier' if engine.arrays(obj) else 'Add an Array modifier'
    if restore:
        return None
    if not mod.show_viewport:
        return 'Enable Array in viewport'
    if mod.type == 'ARRAY':
        if mod.start_cap or mod.end_cap:
            return 'Remove Start and End Caps'
        if mod.use_merge_vertices:
            return 'Turn off Merge on the Array'
    elif engine.merged(mod):
        return 'Turn off Merge on the Array'
    for m in obj.modifiers:
        if m == mod:
            break
        if m.show_viewport and engine.is_array(m) and m.type == 'NODES' and not engine.realized(m):
            return "Enable Realize Instances on the earlier Array"
    masks.validate(obj, mod)
    return None


def _check(context, obj, mod, restore=False):
    reason = _problem(context, obj, mod, restore)
    if reason:
        raise masks.MaskError(reason)


def _count(context, obj, mod):
    if mod.type == 'ARRAY':
        if mod.fit_type == 'FIXED_COUNT':
            return mod.count
        return engine._measure(context, obj, mod)[0]
    return engine._node_matrices(context, obj, mod, False, 1, count_only=True)


def _orphaned(obj, options):
    ids = {m.persistent_uid for m in options}
    return [m for m in obj.modifiers if masks.role(m) and masks.owner(m) not in ids]


def _changed(added, restored):
    return f"Excluded {len(added)}  |  Restored {len(restored)}"


def _restore(obj, mod, requested):
    with masks.recover(obj, mod):
        gaps = masks.excluded(obj, mod)
        restored = gaps & requested
        if not restored:
            raise masks.MaskError("No excluded positions in this selection")
        masks.write(obj, mod, gaps - restored)
    return f"Restored {len(restored)}"


class AWLITE_OT_elements(bpy.types.Operator):
    bl_idname = "array_workshop_lite.elements"
    bl_label = "Edit Array Exclusions (Lite)"
    bl_options = {'UNDO', 'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return safety.can_edit_active(context)

    action: EnumProperty(
        items=(
            ('EXCLUDE', 'Exclude', ''),
            ('RESTORE', 'Restore', ''),
            ('RESET', 'Restore All', ''),
            ('CLEAN', 'Clean Up', ''),
        ),
        options={'SKIP_SAVE'},
    )
    numbers: StringProperty(name="Numbers", options={'SKIP_SAVE'})
    target_name: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return {
            'EXCLUDE': "Hide positions in Numbers without changing Array count or offsets",
            'RESTORE': "Bring back the excluded positions listed in Numbers",
            'RESET': "Restore all excluded copies on this Array, including positions outside Count",
            'CLEAN': "Remove leftover exclusion modifiers whose Array was removed",
        }.get(props.action, "Manage Array exclusions")

    def execute(self, context):
        try:
            obj, opts, mod = _source(context, self.target_name)
            safety.check(context, [obj])
            issue = masks.compatibility_issue(obj)
            if issue:
                raise masks.MaskError(issue)
            if self.action == 'CLEAN':
                orphaned = _orphaned(obj, opts)
                if not orphaned:
                    raise masks.MaskError("No orphaned helpers")
                masks.remove(obj, extras=orphaned)
                self.report({'INFO'}, "Removed orphaned helpers")
                return {'FINISHED'}
            _check(context, obj, mod, self.action in {'RESET', 'RESTORE'})
            if self.action == 'RESET':
                # Remove only this modifier's helpers, even if a helper has been
                # moved, disabled or deleted. No need to evaluate the mesh.
                if not masks.parts(obj, mod):
                    raise masks.MaskError("There are no excluded copies")
                masks.write(obj, mod, set())
                self.report({'INFO'}, "All excluded elements restored")
                return {'FINISHED'}
            count = _count(context, obj, mod) if self.action == 'EXCLUDE' else None
            requested = masks.parse(self.numbers, count)
            if not requested:
                raise masks.MaskError("Enter element numbers, e.g. 2, 4-6")
            if self.action == 'RESTORE':
                self.report({'INFO'}, _restore(obj, mod, requested))
                return {'FINISHED'}
            old = masks.excluded(obj, mod)
            new = old | requested
            if new == old:
                raise masks.MaskError("Already excluded")
            masks.write(obj, mod, new)
            self.report({'INFO'}, f"Excluded {len(new - old)}")
            return {'FINISHED'}
        except (engine.SplitError, masks.MaskError) as exc:
            self.report({'WARNING'}, str(exc))
        except Exception as exc:
            traceback.print_exc()
            self.report({'ERROR'}, "Cannot edit exclusions: " + str(exc))
        return {'CANCELLED'}


_live = None


def _render(state, labels):
    ctx = bpy.context
    if state is not _live or state['error'] or ctx.area != state['area']:
        return
    overlay = state['overlay']
    try:
        if labels:
            overlay.draw_labels(ctx.region, ctx.preferences.system.ui_scale or 1.0)
        else:
            overlay.draw_mesh()
    except Exception as exc:
        traceback.print_exc()
        state['error'] = str(exc) or 'Could not draw the preview'


def stop(*unused):
    global _live
    state, _live = _live, None
    if not state:
        return
    for h in state['handlers']:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
        except (RuntimeError, ValueError, ReferenceError):
            pass
    if stop in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(stop)
    try:
        state['workspace'].status_text_set(None)
        state['area'].tag_redraw()
    except (RuntimeError, ReferenceError):
        pass


_NAV = {
    'MIDDLEMOUSE',
    'WHEELUPMOUSE',
    'WHEELDOWNMOUSE',
    'TRACKPADPAN',
    'TRACKPADZOOM',
    'NUMPAD_1',
    'NUMPAD_2',
    'NUMPAD_3',
    'NUMPAD_4',
    'NUMPAD_5',
    'NUMPAD_6',
    'NUMPAD_7',
    'NUMPAD_8',
    'NUMPAD_9',
    'NUMPAD_PLUS',
    'NUMPAD_MINUS',
    'NDOF_MOTION',
}


class AWLITE_OT_pick(bpy.types.Operator):
    bl_idname = "array_workshop_lite.pick"
    bl_label = "Pick to Exclude (Lite)"
    bl_options = {'UNDO'}

    target_name: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    restore: BoolProperty(name="Restore", default=False, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        tip = (
            "Pick red ghosts to restore excluded copies"
            if props.restore
            else "Click to exclude or restore copies. Excluded copies appear as red ghosts"
        )
        return tip + ". Shift-click for a range. Enter applies, Esc cancels"

    @classmethod
    def poll(cls, context):
        return (
            context.area is not None
            and context.area.type == 'VIEW_3D'
            and _live is None
            and safety.can_edit_active(context)
            and bool(engine.arrays(context.active_object))
        )

    def invoke(self, context, event):
        global _live
        try:
            obj, options, mod = _source(context, self.target_name)
            _check(context, obj, mod)
            for other in list(obj.modifiers)[obj.modifiers.find(mod.name) + 1 :]:
                if other in options and other.show_viewport:
                    raise masks.MaskError("Pick on the last Array, or use Numbers for this Array")
            safety.check(context, [obj])
            restoring = self.restore
            changes = Changes(masks.excluded(obj, mod), restoring)
            hitmap = HitMap(context, obj, mod, changes.allowed)
            if restoring and not any(i <= len(hitmap.frames) for i in changes.allowed):
                raise masks.MaskError("No matching slots in the current Count. Use Numbers or increase Count")
            overlay = Overlay(hitmap, changes)
            self._state = _live = {
                'area': context.area,
                'workspace': context.workspace,
                'obj': obj,
                'id': mod.persistent_uid,
                'overlay': overlay,
                'error': None,
                'handlers': [],
            }
            for stage in ('POST_VIEW', 'POST_PIXEL'):
                h = bpy.types.SpaceView3D.draw_handler_add(
                    _render, (_live, stage == 'POST_PIXEL'), 'WINDOW', stage
                )
                _live['handlers'].append(h)
            bpy.app.handlers.load_pre.append(stop)
            select = "Select / deselect" if restoring else "Exclude / restore"
            action = "Restore" if restoring else "Apply"
            context.workspace.status_text_set(
                f"[Enter]  {action}     [Esc]  Cancel       |       LMB  {select}     "
                "Shift+LMB  Range     Ctrl+Z  Undo pick     MMB  Orbit"
            )
            context.window_manager.modal_handler_add(self)
            context.area.tag_redraw()
            return {'RUNNING_MODAL'}
        except Exception as exc:
            stop()
            if not isinstance(exc, (engine.SplitError, masks.MaskError)):
                traceback.print_exc()
            self.report({'WARNING'}, str(exc))
            return {'CANCELLED'}

    def cancel(self, context):
        if _live is getattr(self, '_state', None):
            stop()

    def modal(self, context, event):
        state = self._state
        if _live is not state:
            return {'CANCELLED'}
        try:
            obj = state['obj']
            if (
                event.type in {'ESC', 'RIGHTMOUSE', 'WINDOW_DEACTIVATE'}
                or context.area != state['area']
                or context.active_object != obj
                or context.mode != 'OBJECT'
                or context.workspace != state['workspace']
            ):
                stop()
                return {'CANCELLED'}
            if state['error']:
                raise masks.MaskError(state['error'])
            view = state['overlay']
            edits = view.changes
            if event.type in _NAV or (event.type == 'LEFTMOUSE' and event.alt):
                view.hover = None
                return {'PASS_THROUGH'}
            if event.value == 'PRESS' and event.type in {'RET', 'NUMPAD_ENTER', 'SPACE'}:
                mod = next((m for m in engine.arrays(obj) if m.persistent_uid == state['id']), None)
                _check(context, obj, mod)
                safety.check(context, [obj])
                stop()
                if edits.after == edits.before:
                    return {'CANCELLED'}
                if masks.excluded(obj, mod) != edits.original or _count(context, obj, mod) != len(
                    view.pick.frames
                ):
                    raise masks.MaskError("The Array changed. Pick again")
                if edits.restoring:
                    message = _restore(obj, mod, edits.after)
                else:
                    masks.write(obj, mod, edits.after)
                    message = _changed(edits.after - edits.before, edits.before - edits.after)
                context.window_manager.array_workshop_lite_settings.numbers = ''
                self.report({'INFO'}, message)
                return {'FINISHED'}
            if event.type == 'Z' and event.ctrl and event.value == 'PRESS':
                edits.undo()
                context.area.tag_redraw()
            if event.type in {'MOUSEMOVE', 'LEFTMOUSE'}:
                view.pos = (event.mouse_x, event.mouse_y)
                region = _window_at(context.area, view.pos)
                view.hover = view.pick.mouse(context, region, view.pos) if region else None
                if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
                    edits.toggle(view.hover, event.shift)
                context.area.tag_redraw()
            return {'RUNNING_MODAL'}
        except Exception as exc:
            stop()
            if not isinstance(exc, (masks.MaskError, engine.SplitError)):
                traceback.print_exc()
            self.report({'WARNING'}, str(exc))
            return {'CANCELLED'}


def _button(layout, action, mod, label, icon, numbers=''):
    p = layout.operator('array_workshop_lite.elements', text=label, icon=icon)
    p.action = action
    p.numbers = numbers
    p.target_name = mod.name if mod else ''
    return p


def _picker(layout, mod, restore=False):
    label = 'Restore' if restore else 'Pick to Exclude'
    op = layout.operator('array_workshop_lite.pick', text=label, icon='EYEDROPPER')
    op.target_name = mod.name
    op.restore = restore


def draw_panel(ui, context):
    from . import sidebar, _status

    cfg = context.window_manager.array_workshop_lite_settings
    obj, options, mod = _source(context)
    if not safety.can_edit_active(context) or masks.compatibility_issue(obj):
        _status(ui, context, _problem(context, obj, mod) or 'Select a local mesh')
        return
    if _orphaned(obj, options):
        _button(ui, 'CLEAN', None, 'Clean Up Orphan Helpers', 'TRASH')
    try:
        issue = _problem(context, obj, mod)
    except (engine.SplitError, masks.MaskError) as exc:
        issue = str(exc)
    if issue:
        _status(ui, context, issue)
    if mod is None:
        return
    later = any(m.show_viewport for m in options[options.index(mod) + 1 :])
    if later and not issue:
        _status(ui, context, 'Use Numbers for an earlier Array')

    box = ui.column(align=True)
    pick = box.row()
    pick.enabled = not later and not issue
    pick.scale_y = 1.15
    _picker(pick, mod)
    sidebar.numbers(box, context, cfg)
    typed = bool(cfg.numbers.strip())
    if typed:
        action = box.row(align=True)
        action.enabled = not issue
        _button(action, 'EXCLUDE', mod, 'Exclude', 'HIDE_ON', cfg.numbers)

    restore = sidebar.pair(box, context, 236)
    single = restore.row(align=True)
    has_gaps = bool(masks.summary(obj, mod))
    if typed:
        single.enabled = has_gaps
        _button(single, 'RESTORE', mod, 'Restore', 'HIDE_OFF', cfg.numbers)
    else:
        single.enabled = has_gaps and not later and not issue
        _picker(single, mod, restore=True)
    bulk = restore.row(align=True)
    bulk.enabled = bool(masks.parts(obj, mod))
    _button(bulk, 'RESET', mod, 'Restore All', 'LOOP_BACK')
