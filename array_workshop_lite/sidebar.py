# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent, collapsible panels for the 3D View sidebar."""

import bpy
from bpy.props import StringProperty

from . import elements, engine, masks


def width(context):
    """Region width in logical pixels, before the tab strip and panel insets."""
    return context.region.width / (context.preferences.system.ui_scale or 1.0)


def wide(context, minimum=245):
    return width(context) >= minimum


def pair(ui, context, minimum=245, *, fraction=None):
    if not wide(context, minimum):
        return ui.column(align=True)
    if fraction is not None:
        return ui.split(factor=fraction, align=True)
    return ui.row(align=True)


def field(ui, context, label, label_width=66, field_width=88):
    """Give text and object fields room for the label even on a narrow panel."""
    # The tab strip, margins and scrollbar take ~54 logical pixels in both versions.
    available = width(context) - 56
    if available < label_width + field_width:
        block = ui.column(align=True)
        block.label(text=label)
        return block
    block = ui.split(factor=label_width / available, align=True)
    block.label(text=label + ':')
    return block.row(align=True)


def numbers(ui, context, cfg, key='numbers', label_width=66):
    field(ui, context, 'Numbers', label_width).prop(cfg, key, text='', placeholder='2, 4-6')


def caption(ui, context, text, icon='NONE'):
    """Wrap static descriptions and counts at word boundaries."""
    from textwrap import wrap

    available = width(context) - 60 - (20 if icon != 'NONE' else 0)
    limit = max(10, int(available / 6.6))
    if len(text) > limit and text.endswith(')') and ' (' in text:
        name, detail = text.rsplit(' (', 1)
        lines = [name, '(' + detail]
    else:
        lines = wrap(text, limit, break_long_words=False, break_on_hyphens=False) or ['']
    col = ui.column(align=True) if len(lines) > 1 else ui
    for i, line in enumerate(lines):
        col.label(text=line, icon='BLANK1' if i and icon != 'NONE' else icon)


class AWLITE_MT_target(bpy.types.Menu):
    bl_label = 'Active Array'

    def draw(self, context):
        obj = context.active_object
        choices = engine.arrays(obj)
        current = engine.target(obj, choices)
        for m in choices:
            item = self.layout.operator(
                'array_workshop_lite.target',
                text=m.name,
                icon='CHECKMARK' if current == m else 'MOD_ARRAY',
                translate=False,
            )
            item.name = m.name


_DEFAULT_TAB = 'Array Workshop Lite'


class AWLITE_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    tab_name: StringProperty(name='Sidebar Tab', default=_DEFAULT_TAB)

    def draw(self, context):
        row = self.layout.row(align=True)
        row.label(text='Sidebar Tab')
        row.operator(
            'array_workshop_lite.rename_tab', text=_tab_label(self), icon='GREASEPENCIL', translate=False
        )


def _tab_label(prefs):
    if not prefs or not prefs.tab_name:
        return _DEFAULT_TAB
    return prefs.tab_name


def _preferences(context):
    entry = context.preferences.addons.get(__package__)
    return entry.preferences if entry else None


class AWLITE_OT_rename_tab(bpy.types.Operator):
    bl_idname = 'array_workshop_lite.rename_tab'
    bl_label = 'Rename Sidebar Tab'
    bl_description = 'Change the 3D View sidebar label only. Leave empty to restore Array Workshop Lite'
    bl_options = {'INTERNAL'}
    name: StringProperty(name='Name', maxlen=63, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        self.name = PANELS[0].bl_category
        return context.window_manager.invoke_props_dialog(self, width=285)

    def draw(self, context):
        self.layout.prop(self, 'name')
        self.layout.label(text='Leave empty to restore Array Workshop Lite')

    def execute(self, context):
        prefs = _preferences(context)
        if not prefs:
            return {'CANCELLED'}
        name = self.name.strip() or _DEFAULT_TAB
        if not name.isprintable() or len(name.encode('utf-8')) > 63:
            self.report({'WARNING'}, 'Choose a shorter, single-line tab label')
            return {'CANCELLED'}
        previous = PANELS[0].bl_category
        if name == previous:
            return {'FINISHED'}
        try:
            _relabel(name)
            prefs.tab_name = name
        except Exception as exc:
            _relabel(previous)
            self.report({'ERROR'}, 'Could not rename the sidebar tab: ' + str(exc))
            return {'CANCELLED'}
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'VIEW_3D':
                    area.tag_redraw()
        return {'FINISHED'}


def _relabel(name):
    for cls in reversed(PANELS):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    for cls in PANELS:
        cls.bl_category = name
        bpy.utils.register_class(cls)


class _Sidebar:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = _DEFAULT_TAB
    bl_options = {'DEFAULT_CLOSED'}


class AWLITE_PT_sidebar_settings(_Sidebar, bpy.types.Panel):
    bl_label = 'Settings'

    def draw_header_preset(self, context):
        self.layout.label(text='1.0.0', translate=False)

    def draw(self, context):
        from . import _status

        cfg = context.window_manager.array_workshop_lite_settings
        obj = context.active_object
        choices = engine.arrays(obj)
        mod = engine.target(obj, choices)
        ui = self.layout
        if len(choices) > 1:
            row = ui.row(align=True)
            row.enabled = bool(obj.is_editable and not obj.override_library)
            row.menu('AWLITE_MT_target', text=mod.name, icon='MOD_ARRAY', translate=False)
        row = pair(ui, context, 262)
        row.prop(cfg, 'keep_original')
        row.prop(cfg, 'custom_names')
        if cfg.custom_names:
            col = ui.column(align=True)
            field(col, context, 'Pattern', 58).prop(cfg, 'pattern', text='')
            col.prop(cfg, 'start')
            source = obj
            try:
                parts = engine.name_parts(cfg.pattern, source.name if source else 'Prop')
                col.label(text=engine.format_name(parts, cfg.start), icon='OBJECT_DATA', translate=False)
            except (engine.SplitError, masks.MaskError) as exc:
                _status(ui, context, str(exc))


class AWLITE_PT_sidebar_elements(_Sidebar, bpy.types.Panel):
    bl_label = 'Exclude'

    def draw(self, context):
        elements.draw_panel(self.layout, context)


class AWLITE_PT_sidebar_split(_Sidebar, bpy.types.Panel):
    bl_label = 'Split Array'

    def draw(self, context):
        from . import _status

        cfg = context.window_manager.array_workshop_lite_settings
        obj, choices, mod = elements._source(context)
        ui = self.layout
        if mod:
            label = engine.kind(mod)
            if mod.type == 'ARRAY' and mod.fit_type == 'FIXED_COUNT':
                label += f'  ×  {mod.count}'
            caption(ui, context, label, 'MOD_ARRAY')
            if masks.summary(obj, mod):
                caption(ui, context, 'Skips excluded elements', 'HIDE_ON')
        try:
            error = engine.problem(context, obj, mod, choices)
            if not error and cfg.custom_names:
                engine.name_parts(cfg.pattern, '')
        except (engine.SplitError, masks.MaskError) as exc:
            error = str(exc)
        if error:
            _status(ui, context, error)
            return
        buttons = pair(ui, context, 246, fraction=0.56)
        buttons.scale_y = 1.12
        for linked, title, icon in ((False, 'Independent', 'DUPLICATE'), (True, 'Linked', 'LINKED')):
            op = buttons.operator('array_workshop_lite.split', text=title, icon=icon)
            op.linked = linked
            op.target_name = mod.name
            op.keep_original = cfg.keep_original
            op.custom_names = cfg.custom_names
            op.pattern = cfg.pattern
            op.start = cfg.start


PANELS = (AWLITE_PT_sidebar_settings, AWLITE_PT_sidebar_elements, AWLITE_PT_sidebar_split)
CLASSES = (AWLITE_Preferences, AWLITE_OT_rename_tab, AWLITE_MT_target) + PANELS


def prepare():
    # Normal headers participate in Blender's standard ordering. Only our own
    # panels receive an order, following the currently registered categories.
    prefs = _preferences(bpy.context)
    label = _tab_label(prefs)
    tail = 99
    for cls in bpy.types.Panel.__subclasses__():
        if (
            getattr(cls, 'bl_space_type', None) == 'VIEW_3D'
            and getattr(cls, 'bl_region_type', None) == 'UI'
            and getattr(cls, 'bl_category', None)
            and cls not in PANELS
            and cls.is_registered
        ):
            order = getattr(cls, 'bl_order', 0)
            if isinstance(order, int):
                tail = max(tail, order)
    tail = min(tail, 2147483647 - len(PANELS))
    for i, cls in enumerate(PANELS, 1):
        cls.bl_order = tail + i
        cls.bl_category = label
