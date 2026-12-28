# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw picker previews without modifying the live array."""

from . import hud


# Draw colors describe the pending result. The real modifier is untouched
# during picking, so Esc is an actual cancellation even on complex scenes.
_RED = (1.0, 0.055, 0.028, 0.32)
_GHOST = (0.91, 0.095, 0.052, 0.16)
_GREEN = (0.025, 0.86, 0.36, 0.34)
_HOVER = (0.045, 0.48, 1.0, 0.34)


class Overlay:
    def __init__(self, hitmap, changes):
        self.pick = hitmap
        self.changes = changes
        self.hover = None
        self.pos = None
        self.shader = None

    def draw_mesh(self):
        import gpu
        from gpu_extras.batch import batch_for_shader

        if self.shader is None:
            self.shader = gpu.shader.from_builtin('UNIFORM_COLOR')
            self.batch = batch_for_shader(
                self.shader, 'TRIS', {"pos": self.pick.points}, indices=self.pick.tris
            )
        old_blend = gpu.state.blend_get()
        old_depth = gpu.state.depth_test_get()
        old_write = gpu.state.depth_mask_get()
        try:
            gpu.state.blend_set('ALPHA')
            gpu.state.depth_test_set('NONE')
            gpu.state.depth_mask_set(False)
            pending = self.changes.after
            original = self.changes.before
            if self.changes.restoring:
                colors = {i: (_GREEN if i in pending else _GHOST) for i in self.changes.allowed}
            else:
                colors = {i: (_GHOST if i in original else _RED) for i in pending}
                colors.update({i: _GREEN for i in original - pending})
            if self.hover:
                if self.changes.restoring:
                    colors[self.hover] = (0.06, 1.0, 0.43, 0.48) if self.hover in pending else _HOVER
                elif self.hover in pending:
                    colors[self.hover] = (1.0, 0.18, 0.07, 0.44)
                elif self.hover in original:
                    colors[self.hover] = (0.06, 1.0, 0.43, 0.46)
                else:
                    colors[self.hover] = _HOVER
            self.shader.bind()
            for i, rgba in colors.items():
                if i < 1 or i > len(self.pick.frames):
                    continue
                with gpu.matrix.push_pop():
                    gpu.matrix.multiply_matrix(self.pick.frames[i - 1])
                    self.shader.uniform_float("color", rgba)
                    self.batch.draw(self.shader)
        finally:
            gpu.state.depth_mask_set(old_write)
            gpu.state.depth_test_set(old_depth)
            gpu.state.blend_set(old_blend)

    def draw_labels(self, region, scale):
        total = len(self.pick.frames)
        n = sum(i <= total for i in self.changes.after)
        action = "Apply"
        counter = f"Excluded  {n} / {total}"
        if self.changes.restoring:
            action = "Restore"
            available = sum(i <= total for i in self.changes.allowed)
            counter = f"Selected  {n} / {available}"
        tooltip = None
        if self.hover:
            selected = self.hover in self.changes.after
            if self.changes.restoring:
                hint = "Deselect" if selected else "Restore"
            else:
                hint = "Restore" if selected else "Exclude"
            tooltip = f"#{self.hover}   {hint}"
        hud.draw(region, scale, counter, action, tooltip, self.pos)
