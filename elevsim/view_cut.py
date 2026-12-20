"""Slice and x-ray for the live Chrono window, applied on top of geometry.Visuals without changing it.

slice = (axis, value, side): the building is cut by the plane axis = value and the part on `side`
(+1 above, -1 below) is not drawn; building boxes that cross the plane are trimmed to it. Pieces whose
centre is higher than `keep_above` (the machine room) are never cut, so you can walk in it.
xray < 1 makes the building shapes see-through. The web exporter does not use this module.
"""
import pychrono as chrono
from . import geometry as GEO

VIEW = dict(xray=1.0, slice=None, keep_above=None)


def _cut_box(size, pos):
    ax, val, side = VIEW["slice"]
    i = "xyz".index(ax)
    lo, hi = pos[i] - size[i] / 2, pos[i] + size[i] / 2
    if side > 0:
        if lo >= val:
            return None
        hi = min(hi, val)
    else:
        if hi <= val:
            return None
        lo = max(lo, val)
    size, pos = list(size), list(pos)
    size[i], pos[i] = hi - lo, (hi + lo) / 2
    return tuple(size), tuple(pos)


def _applies(color, pos):
    if color not in GEO.STRUCT or VIEW["slice"] is None:
        return False
    return VIEW["keep_above"] is None or pos[1] < VIEW["keep_above"]


def install(xray=1.0, slice=None, keep_above=None):
    VIEW.update(xray=xray, slice=slice, keep_above=keep_above)
    V = GEO.Visuals
    if getattr(V, "_view_cut", False):
        return
    box0, add0 = V.box, V._add

    def box(self, body, name, size, pos, color, tag=None, rot=None):
        if rot is None and _applies(color, pos):
            cut = _cut_box(size, pos)
            if cut is None:
                return
            size, pos = cut
        return box0(self, body, name, size, pos, color, tag, rot)

    def _add(self, body, name, shape, rec, pos, rot):
        if rec.get("t") != "box" and _applies(rec["c"], pos):
            ax, val, side = VIEW["slice"]
            if (pos["xyz".index(ax)] - val) * side > 0:
                return
        if rec["c"] in GEO.STRUCT and VIEW["xray"] < 1.0:
            shape.SetColor(chrono.ChColor(*GEO.COL[rec["c"]]))
            shape.GetMaterial(0).SetOpacity(VIEW["xray"])
        return add0(self, body, name, shape, rec, pos, rot)

    V.box, V._add, V._view_cut = box, _add, True
