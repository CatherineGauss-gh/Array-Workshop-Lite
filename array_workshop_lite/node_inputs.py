# SPDX-License-Identifier: GPL-3.0-or-later
"""Geometry Nodes modifier inputs, in RNA since Blender 5.2 and ID properties before that."""

import bpy

_RNA = bpy.app.version >= (5, 2)
_MISSING = object()


def read(modifier, key, default=_MISSING):
    if _RNA:
        socket = getattr(modifier.properties.inputs, key, None)
        if socket is not None:
            return socket.value
        if default is _MISSING:
            raise KeyError(key)
        return default
    if default is _MISSING:
        return modifier[key]
    return modifier.get(key, default)


def write(modifier, key, value):
    """Callers tag the owning object once after setting a batch of inputs."""
    if _RNA:
        getattr(modifier.properties.inputs, key).value = value
    elif isinstance(value, tuple):
        modifier[key][:] = value
    else:
        modifier[key] = value
