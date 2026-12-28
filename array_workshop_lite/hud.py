# SPDX-License-Identifier: GPL-3.0-or-later
"""Pixel-space hints for the two viewport pickers."""

import math

_BG = (0.064, 0.074, 0.089, 0.96)
_INK = (0.043, 0.065, 0.088, 1.0)
_TEXT = (0.96, 0.97, 0.99, 1.0)
_APPLY = (0.50, 0.92, 0.73, 1.0)
_CANCEL = (1.0, 0.66, 0.64, 1.0)
_CORNERS = tuple((math.cos(i * math.pi / 8), math.sin(i * math.pi / 8)) for i in range(17))


def _bounds(region):
    """Avoid the N panel, left toolbar and asset shelf if they overlap the view."""
    import bpy

    left, right, bottom = 0, region.width, 0
    area = bpy.context.area
    if area and area.type == 'VIEW_3D' and region == bpy.context.region:
        for other in area.regions:
            if other.width < 2 or other.height < 2:
                continue
            if other.type == 'TOOLS' and other.x == region.x:
                left = other.width
            elif other.type == 'UI' and other.x + other.width == region.x + region.width:
                right -= other.width
            elif other.type in {'ASSET_SHELF', 'ASSET_SHELF_HEADER', 'HEADER'}:
                end = other.y + other.height - region.y
                if 0 < end < region.height * 0.5:
                    bottom = max(bottom, end)
    return left, right, bottom


def draw(region, scale, counter, action, tooltip, mouse):
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    # Collect all backgrounds and keycaps in one GPU batch.
    vertices, triangles, colors, labels = [], [], [], []

    def rect(x, y, w, h, radius, color):
        start = len(vertices)
        center = (x + w / 2, y + h / 2, 0)
        vertices.append(center)
        r = min(radius, w / 2, h / 2)
        for corner, (cx, cy) in enumerate(
            ((x + w - r, y + h - r), (x + r, y + h - r), (x + r, y + r), (x + w - r, y + r))
        ):
            for i in range(4 * corner, 4 * corner + 5):
                dx, dy = _CORNERS[i]
                vertices.append((cx + r * dx, cy + r * dy, 0))
        n = len(vertices) - start - 1
        colors.extend([color] * (n + 1))
        triangles.extend((start, start + 1 + i, start + 1 + (i + 1) % n) for i in range(n))

    left, right, bottom = _bounds(region)
    size = max(12, round(14 * scale))
    u = size / 14

    def width(text, font):
        blf.size(0, font)
        return math.ceil(blf.dimensions(0, text)[0])

    def label(x, y, text, font, color=_TEXT):
        labels.append((round(x), round(y), text, font, color))

    ksize = max(11, round(13 * u))
    h, gap, pad = round(34 * u), round(7 * u), round(5 * u)
    x0 = x = round(left + 14 * u)
    y0 = y = round(bottom + 18 * u)
    keys = [('Enter', action, _APPLY), ('Esc', 'Cancel', _CANCEL)]
    key_w = [width(key, ksize) + round(16 * u) for key, _, _ in keys]
    group_w = [w + width(lbl, size) + round(26 * u) for w, (_, lbl, _) in zip(key_w, keys)]
    counter_w = width(counter, size) + round(24 * u)
    available = right - x0 - gap
    # In narrow or split viewports wrap whole groups instead of clipping keys.
    wrap_keys = sum(group_w) + gap > available
    wrap_info = counter_w + sum(group_w) + 2 * gap > available
    if wrap_info:
        y += (h + gap) * (2 if wrap_keys else 1)
    rect(x, y, counter_w, h, 6 * u, _BG)
    label(x + 12 * u, y + 12 * u, counter, size)
    top = y + h
    if wrap_info:
        y -= h + gap
    else:
        x += counter_w + gap
    for i, (key, lbl, color) in enumerate(keys):
        if i and wrap_keys:
            x, y = x0, y0
        rect(x, y, group_w[i], h, 6 * u, _BG)
        rect(x + pad, y + pad, key_w[i], h - 2 * pad, 4 * u, color)
        label(x + pad + 8 * u, y + 12 * u, key, ksize, _INK)
        label(x + pad + key_w[i] + 8 * u, y + 12 * u, lbl, size)
        x += group_w[i] + gap

    if tooltip and mouse:
        w = width(tooltip, size) + round(20 * u)
        tx = mouse[0] - region.x + round(19 * u)
        if tx + w > right - gap:
            tx = mouse[0] - region.x - w - round(14 * u)
        tx = max(left + gap, tx)
        ty = max(top + gap, mouse[1] - region.y + round(17 * u))
        ty = max(bottom + gap, min(ty, region.height - h - gap))
        rect(tx, ty, w, h - 4 * u, 5 * u, _BG)
        label(tx + 10 * u, ty + 10 * u, tooltip, size)

    shader = gpu.shader.from_builtin('SMOOTH_COLOR')
    batch = batch_for_shader(shader, 'TRIS', {"pos": vertices, "color": colors}, indices=triangles)
    old = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        shader.bind()
        batch.draw(shader)
        for x, y, text, font, color in labels:
            blf.size(0, font)
            blf.position(0, x, y, 0)
            blf.color(0, *color)
            blf.draw(0, text)
    finally:
        gpu.state.blend_set(old)
