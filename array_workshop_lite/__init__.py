# SPDX-License-Identifier: GPL-3.0-or-later
"""Array Workshop Lite - Split and Exclude for native Array modifiers."""

import traceback

import bpy
from bpy.props import BoolProperty, IntProperty, PointerProperty, StringProperty

from . import engine, masks, elements, safety, sidebar


def _keep():
    return BoolProperty(
        name="Keep Original",
        default=False,
        options={'SKIP_SAVE'},
        description="Keep the source with its Array, hidden in this view layer and in renders. "
        "Restore the eye and camera in the Outliner. Linked results use a separate mesh",
    )


def _custom():
    return BoolProperty(
        name="Custom Names",
        default=False,
        options={'SKIP_SAVE'},
        description="Give the visible results consecutive names. When off, use Blender's default names",
    )


def _pattern():
    return StringProperty(
        name="Pattern",
        default="{name}_##",
        maxlen=256,
        options={'SKIP_SAVE'},
        description="Use {name} for the original object name and one group of # for the number. "
        "For example, SM_Wall_### or Prop_##_Low",
    )


def _start():
    return IntProperty(
        name="Start",
        default=1,
        min=0,
        max=99999999,
        options={'SKIP_SAVE'},
        description="First number in the sequence",
    )


class AWLITE_PG_settings(bpy.types.PropertyGroup):
    numbers: StringProperty(
        name="Numbers",
        default="",
        options={'SKIP_SAVE'},
        description="Positions to exclude or restore, e.g. 2, 4-6. Leave empty to restore by picking in the viewport",
    )
    keep_original: _keep()
    custom_names: _custom()
    pattern: _pattern()
    start: _start()


class AWLITE_OT_target(bpy.types.Operator):
    bl_idname = "array_workshop_lite.target"
    bl_label = "Select Array"
    bl_description = "Select the Array for Exclude or Split"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return safety.can_edit_active(context) and bool(engine.arrays(context.active_object))

    name: StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        obj = context.active_object
        m = engine.target(obj, engine.arrays(obj), self.name)
        if not m or not obj.is_editable:
            return {'CANCELLED'}
        obj.modifiers.active = m
        if context.area:
            context.area.tag_redraw()
        return {'FINISHED'}


class AWLITE_OT_split(bpy.types.Operator):
    bl_idname = "array_workshop_lite.split"
    bl_label = "Split Array (Lite)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return safety.can_edit_active(context) and bool(engine.arrays(context.active_object))

    linked: BoolProperty(name="Linked", default=False, options={'SKIP_SAVE'})
    keep_original: _keep()
    custom_names: _custom()
    pattern: _pattern()
    start: _start()
    target_name: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        mode = "Use one shared mesh (Alt+D)" if properties.linked else "Give each result its own mesh (Shift+D)"
        return mode + ". Keep the origin and transform of each visible copy"

    def draw(self, context):
        self.layout.prop(self, 'linked')
        self.layout.prop(self, 'keep_original')
        self.layout.prop(self, 'custom_names')
        if self.custom_names:
            self.layout.prop(self, 'pattern')
            self.layout.prop(self, 'start')

    def invoke(self, context, event):
        settings = context.window_manager.array_workshop_lite_settings
        for key in ('keep_original', 'custom_names', 'pattern', 'start'):
            if not self.properties.is_property_set(key):
                setattr(self, key, getattr(settings, key))
        return self._perform(context, event)

    def execute(self, context):
        return self._perform(context, None)

    def _perform(self, context, event):
        try:
            count = engine.split(
                context,
                self.linked,
                self.keep_original,
                self.pattern if self.custom_names else None,
                self.start,
                self.target_name,
                event is not None,
            )
        except engine.LargeArray as exc:
            new_count = exc.args[0]
            return context.window_manager.invoke_confirm(
                self,
                event,
                title="Split large Array?",
                message=f"This will create {new_count:,} new mesh objects.",
                confirm_text="Split Array",
            )
        except (engine.SplitError, masks.MaskError) as exc:
            self.report({'WARNING'}, str(exc))
            return {'CANCELLED'}
        except Exception as exc:
            traceback.print_exc()
            self.report({'ERROR'}, "Cannot split Array: " + str(exc))
            return {'CANCELLED'}
        mode = "linked" if self.linked else "independent"
        suffix = ". Original hidden in viewport and render" if self.keep_original else ""
        self.report({'INFO'}, f"Split into {count} {mode} objects{suffix}")
        return {'FINISHED'}


def _status(layout, context, message):
    sidebar.caption(layout, context, message, 'INFO')


_CLASSES = (
    AWLITE_PG_settings,
    AWLITE_OT_target,
    AWLITE_OT_split,
    elements.AWLITE_OT_elements,
    elements.AWLITE_OT_pick,
) + sidebar.CLASSES


_registered = []
_properties = []


def _property(owner, name, prop):
    setattr(owner, name, prop)
    _properties.append((owner, name))


def register():
    if _registered:
        return
    if hasattr(bpy.types.WindowManager, 'array_workshop_lite_settings'):
        raise RuntimeError("Another installation of Array Workshop Lite is already enabled")
    try:
        for cls in _CLASSES:
            if cls is sidebar.PANELS[0]:
                sidebar.prepare()
            bpy.utils.register_class(cls)
            _registered.append(cls)
        _property(
            bpy.types.WindowManager, 'array_workshop_lite_settings', PointerProperty(type=AWLITE_PG_settings)
        )
    except Exception:
        unregister()
        raise


def unregister():
    elements.stop()
    while _properties:
        owner, name = _properties.pop()
        if hasattr(owner, name):
            delattr(owner, name)
    while _registered:
        cls = _registered.pop()
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
