# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative world-space bounds for picking. Mesh BVHs do the final test."""

from itertools import chain

import numpy as np


def _spread(bits):
    # Interleave 10 bits from each coordinate to keep nearby boxes adjacent.
    bits = (bits | (bits << 16)) & 0x030000FF
    bits = (bits | (bits << 8)) & 0x0300F00F
    bits = (bits | (bits << 4)) & 0x030C30C3
    return (bits | (bits << 2)) & 0x09249249


def _order(points):
    lo = points.min(axis=0)
    span = np.maximum(points.max(axis=0) - lo, 1e-12)
    x, y, z = _spread(((points - lo) * (1023 / span)).astype(np.uint32)).T
    return np.argsort(x | (y << 1) | (z << 2), kind='stable')


def _box(vertices):
    points = np.asarray(vertices, dtype=np.float64)
    lo, hi = points.min(axis=0), points.max(axis=0)
    return (lo + hi) * 0.5, (hi - lo) * 0.5


class Bounds:
    """Packed, 16-way hierarchy. One leaf per copy."""

    _fanout = 16

    def __init__(self, targets, vertices):
        center, extent = _box(vertices)
        bounds = np.empty((len(targets), 2, 3), dtype=np.float64)
        # Work in small batches to limit transient allocations on long arrays.
        for start in range(0, len(targets), 8192):
            block = targets[start : start + 8192]
            rows = (row[:] for _, frame, _ in block for row in (frame[0], frame[1], frame[2]))
            matrices = np.fromiter(chain.from_iterable(rows), dtype=np.float64, count=12 * len(block)).reshape(
                -1, 3, 4
            )
            basis, move = matrices[:, :3, :3], matrices[:, :3, 3]
            mid = basis @ center + move
            size = np.abs(basis) @ extent
            # Blender's transforms and ray tests are float32. Keep thin faces,
            # hits on edges, and translated local origins inside the box.
            pad = (np.abs(move) + np.abs(mid) + size + 1.0) * 4e-6
            part = bounds[start : start + len(block)]
            part[:, 0] = mid - size - pad
            part[:, 1] = mid + size + pad

        self.index = _order(bounds[:, 0] + bounds[:, 1])
        tree = [bounds[self.index]]
        step = self._fanout
        while len(tree[-1]) > step:
            children = tree[-1]
            offsets = np.arange(0, len(children), step)
            parent = np.empty((len(offsets), 2, 3), dtype=np.float64)
            parent[:, 0] = np.minimum.reduceat(children[:, 0], offsets, axis=0)
            parent[:, 1] = np.maximum.reduceat(children[:, 1], offsets, axis=0)
            tree.append(parent)
        self.levels = tree[::-1]
        self.children = np.arange(step)

    def candidates(self, origin, ray):
        point = np.asarray(origin, dtype=np.float64)
        direction = np.asarray(ray, dtype=np.float64)
        parallel = direction == 0
        # Treat zero components explicitly. This also handles a ray lying
        # exactly on a slab boundary without introducing infinities times zero.
        reciprocal = 1.0 / np.where(parallel, 1.0, direction)
        parallel_axes = np.flatnonzero(parallel)
        indices = np.arange(len(self.levels[0]))
        for level, boxes in enumerate(self.levels):
            if level:
                indices = (indices[:, None] * self._fanout + self.children).ravel()
                indices = indices[indices < len(boxes)]
            slab = boxes[indices] - point
            dist = slab * reciprocal
            near = np.minimum(dist[:, 0], dist[:, 1])
            far = np.maximum(dist[:, 0], dist[:, 1])
            for axis in parallel_axes:
                near[:, axis] = 0.0
                far[:, axis] = np.where((slab[:, 0, axis] <= 0.0) & (slab[:, 1, axis] >= 0.0), np.inf, -1.0)
            indices = indices[far.min(axis=1) >= np.maximum(0.0, near.max(axis=1))]
            if not len(indices):
                return ()
        # Preserve the old tie-breaker for coincident faces and edge hits.
        return np.sort(self.index[indices])
