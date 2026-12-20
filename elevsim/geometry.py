"""Building slice and equipment layout, shared by the Chrono model (visual shapes) and the exporter.

Global metres: y up (floor 0 sill at y=0), x across the hoistway (the door opens to +x),
z from the back wall (-) to the landing (+). Bodies start with identity rotation, so a shape's
local position is its global position minus the body's starting position.

Layout of a typical Buenos Aires mid-rise geared traction elevator (machine room on top):
car 1.8 x 1.35 m inside with a single side-opening 800 mm SIDOOR panel, counterweight behind the
car, worm-geared machine above the hoistway with the sheave axis along x, deflector sheave that
moves the counterweight ropes to the back, overspeed governor in the machine room with its
tension pulley in the pit, spring buffers in the pit.
"""
import math
import pychrono as chrono

FH, FLOORS = 3.2, 6
TOP = FLOORS * FH + 1.5            # headroom reference: matches HOIST["headroom_y"]
PIT = -1.6
MR = TOP + 0.4                      # machine-room floor (top of slab)
MRH = 2.6
# hoistway, inside faces of the walls
HX0, HX1, HZ0, HZ1 = -1.0, 1.8, -1.2, 0.97
WALL = 0.2
# lobby / building slice around the hoistway
BX0, BX1, BZ1 = -3.2, 4.0, 4.2

# machine room, inner faces of its walls (x0, x1, z0, z1); door in the +z wall
MR_IN = (HX0 - WALL - 0.4 + WALL, HX1 + WALL + 0.6 - WALL, HZ0 - WALL - 0.2 + WALL, HZ1 + WALL + 0.5 - WALL)
MR_DOOR = (MR_IN[1] - 0.8, MR_IN[3])     # centre x of the door opening, its wall face z
# travel cable: fixed end at the mid-hoistway junction box (the car end hangs from TAG travel_hook)
TRAVEL_FIX = (HX0 + 0.11, (TOP + PIT) / 2 - 0.03, -0.4)

# car
CAR_X, CAR_Z = 0.4, 0.12            # car centre line (ropes, rails)
CAR_W, CAR_D, CAB_H = 1.8, 1.35, 2.2
CAR_FRONT = 0.80
CAR_RAIL_X = (-0.78, 1.58)
CAR_HITCH = (CAR_X, 3.05, CAR_Z)   # car-local rope hitch on the crosshead
# counterweight (behind the car)
CW_X, CW_Z, CW_H = CAR_X, -0.98, 2.0
CW_RAIL_X = (CW_X - 0.52, CW_X + 0.52)
CW_HITCH = (0.0, CW_H / 2 + 0.25, 0.0)
CW_TOP_AT_FLOOR0 = 17.4             # cw top when the car is at floor 0
# machine (above the hoistway)
SHEAVE_R = 0.3
SHEAVE = (CAR_X, MR + 1.0, CAR_Z - SHEAVE_R)            # axis x; car rope leaves its front side
GEARBOX = (CAR_X + 0.5, SHEAVE[1] - 0.05, SHEAVE[2])
DRUM_Z = SHEAVE[2] + 0.62
DRUM_R = 0.16
MOTOR_Z = DRUM_Z + 0.5
ROTOR = (GEARBOX[0], SHEAVE[1] - 0.38, (DRUM_Z + MOTOR_Z) / 2)   # worm / motor shaft, axis z
DEFL_R = 0.17
DEFL = (CAR_X, MR - 0.45, CW_Z + DEFL_R)                # axis x; cw rope leaves its back side
GOV_R = 0.15
GOV = (-0.62, MR + 0.55, 0.62)                          # governor sheave, axis z; rope on its left side
GOV_PIT = (GOV[0], PIT + 0.5, GOV[2])
GOV_ARM = (GOV[0] - GOV_R, 0.2, GOV[2])                 # car-local clamp of the governor rope (safety lever)
# door
DOOR_Z = 0.86
LANDING_Z = 0.93
PULLEY = (1.18, 2.52, DOOR_Z)                            # car-local belt pulley (M3 output)
ROLLERS = [(-0.28, 2.42, DOOR_Z), (0.28, 2.42, DOOR_Z)]  # door-local hanger rollers
ROLLER_R = 0.025


def _c(h): return ((h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255)
COL = dict(concrete=_c(0xa9a59d), slab=_c(0x8d8880), block=_c(0xe3ddd2), earth=_c(0x7a5a3e), corridor=_c(0xbfb6a6),
           tile=_c(0xd8d2c6), frame=_c(0x8a9097), vent=_c(0x3a3f46), light=_c(0xfff2b0), wood=_c(0x8a6a4a),
           steel=_c(0xb9bec4), rail=_c(0x5f646b), dark=_c(0x2b2e33), paint=_c(0x47637a), green=_c(0x4f6b4a),
           car=_c(0xc8ccd1), cabin=_c(0xd9d2c3), door=_c(0xc9ccd0), landing=_c(0x9aa3ad), kit=_c(0xf5c400),
           belt=_c(0x1d1f22), cw=_c(0x50555c), motor=_c(0x2f5d8a), bronze=_c(0xb08d57), stripe=_c(0xf4f2ee),
           at40=_c(0x3c8dbc), rubber=_c(0x1a1a1a), red=_c(0xb3332f),
           c_black=_c(0x141414), c_gray=_c(0x6d7073), c_green=_c(0x2f7d4f), c_orange=_c(0xd9822b), c_blue=_c(0x2b5fb3),
           c_brown=_c(0x6b4423), c_ye=_c(0x9bbf2a), duct=_c(0xa7aaad), pcb=_c(0x2d6b3c), drive=_c(0x1f3550), terminal=_c(0x8c9196),
           c_kit=_c(0xe0b000), c_lblue=_c(0x5aa9e6), cabinet=_c(0xd3d4cf), white=_c(0xeeeeea), chip=_c(0x202020))
STRUCT = {"concrete", "slab", "block", "earth", "corridor", "tile", "frame", "vent", "light", "wood"}


# Chrono window only (the web exporter ignores these): x-ray opacity for the building and a slice plane.
# slice = (axis, value, side): the building is cut by the plane axis = value and the part on side
# (+1 above, -1 below) is not drawn; boxes that cross the plane are trimmed to it.
VIEW = dict(xray=1.0, slice=None)


def _clip_box(size, pos):
    """Trim a building box to the slice plane; returns (size, pos) or None when it lies wholly beyond."""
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


def _hidden(rec, pos):
    if rec["c"] not in STRUCT or VIEW["slice"] is None:
        return False
    ax, val, side = VIEW["slice"]
    i = "xyz".index(ax)
    return (pos[i] - val) * side > 0


class Visuals:
    """Adds Chrono visual shapes to bodies and keeps a plain record of them for the web exporter."""

    def __init__(self):
        self.shapes = {}     # body name -> list of dicts

    def _add(self, body, name, shape, rec, pos, rot):
        p0 = body.GetPos()
        local = chrono.ChVector3d(pos[0] - p0.x, pos[1] - p0.y, pos[2] - p0.z)
        shape.SetColor(chrono.ChColor(*COL[rec["c"]]))
        if rec["c"] in STRUCT and VIEW["xray"] < 1.0:
            shape.GetMaterial(0).SetOpacity(VIEW["xray"])
        if not _hidden(rec, pos):
            body.AddVisualShape(shape, chrono.ChFramed(local, rot))
        rec["p"] = [round(local.x, 4), round(local.y, 4), round(local.z, 4)]
        self.shapes.setdefault(name, []).append(rec)

    def box(self, body, name, size, pos, color, tag=None, rot=None):
        if VIEW["slice"] is not None and color in STRUCT and rot is None:
            cut = _clip_box(size, pos)
            if cut is None:
                return
            if cut[0] != tuple(size):
                self._cut(body, cut[0], cut[1], color)
                return
        sh = chrono.ChVisualShapeBox(*size)
        rec = dict(t="box", s=[round(v, 4) for v in size], c=color, tag=tag)
        if rot is not None:
            rec["q"] = [round(v, 6) for v in (rot.e0, rot.e1, rot.e2, rot.e3)]
        self._add(body, name, sh, rec, pos, rot if rot is not None else chrono.QUNIT)

    def _cut(self, body, size, pos, color):
        """A trimmed building box: Chrono window only, not recorded for the exporter."""
        sh = chrono.ChVisualShapeBox(*size)
        sh.SetColor(chrono.ChColor(*COL[color]))
        if VIEW["xray"] < 1.0:
            sh.GetMaterial(0).SetOpacity(VIEW["xray"])
        p0 = body.GetPos()
        body.AddVisualShape(sh, chrono.ChFramed(chrono.ChVector3d(pos[0] - p0.x, pos[1] - p0.y, pos[2] - p0.z), chrono.QUNIT))

    def cyl(self, body, name, r, h, pos, axis, color, tag=None):
        """Cylinder of radius r and length h along axis 'x', 'y' or 'z' (Chrono cylinders run along local z)."""
        rot = {"z": chrono.QUNIT, "x": chrono.QuatFromAngleY(math.pi / 2), "y": chrono.QuatFromAngleX(-math.pi / 2)}[axis]
        sh = chrono.ChVisualShapeCylinder(r, h)
        self._add(body, name, sh, dict(t="cyl", r=round(r, 4), h=round(h, 4), a=axis, c=color, tag=tag), pos, rot)

    def seg(self, body, name, a, b, r, color, tag=None):
        """Round cable or rod from a to b (global points)."""
        A, Bv = chrono.ChVector3d(*a), chrono.ChVector3d(*b)
        d = Bv - A; L = d.Length()
        if L < 1e-6:
            return
        rot = chrono.QuatFromVec2Vec(chrono.ChVector3d(0, 0, 1), d * (1.0 / L))
        m = A + d * 0.5
        sh = chrono.ChVisualShapeCylinder(r, L)
        rec = dict(t="cyl", r=round(r, 4), h=round(L, 4), a="z", c=color, tag=tag, q=[round(v, 6) for v in (rot.e0, rot.e1, rot.e2, rot.e3)])
        self._add(body, name, sh, rec, (m.x, m.y, m.z), rot)

    def sphere(self, body, name, r, pos, color, tag=None):
        sh = chrono.ChVisualShapeSphere(r)
        self._add(body, name, sh, dict(t="sph", r=round(r, 4), c=color, tag=tag), pos, chrono.QUNIT)

    def run(self, body, name, pts, r, color, tag=None):
        """Cable along a polyline: straight pieces with a ball at each bend so it reads as one bent cable."""
        for i in range(1, len(pts)):
            self.seg(body, name, pts[i - 1], pts[i], r, color, tag if i == 1 else None)
        for p in pts[1:-1]:
            self.sphere(body, name, r, p, color)

    def spokes(self, body, name, centre, r, length, axis, n, color="stripe"):
        """Flat bars across a rotating disc, so its turning is visible."""
        for k in range(n):
            a = k * math.pi / n
            if axis == "z":
                rot, size = chrono.QuatFromAngleZ(a), (2 * r * 0.85, 0.035, length * 1.04)
            else:
                rot, size = chrono.QuatFromAngleX(a), (length * 1.04, 2 * r * 0.85, 0.035)
            self.box(body, name, size, centre, color, None, rot)


# ----------------------------------------------------------------------------------------------
def build_static(vis, ground):
    """Building slice and every fixed piece of equipment, all on the ground body."""
    b, n = ground, "ground"
    S = lambda size, pos, c, tag=None: vis.box(b, n, size, pos, c, tag)
    cx = (HX0 + HX1) / 2
    wx0, wx1, wz0, wz1 = HX0 - WALL, HX1 + WALL, HZ0 - WALL, HZ1 + WALL     # outer faces of the hoistway walls
    H = MR - PIT
    # hoistway walls: back, left, right full height; the front wall is built floor by floor around the doors
    S((wx1 - wx0, H, WALL), (cx, PIT + H / 2, HZ0 - WALL / 2), "concrete")
    S((WALL, H, HZ1 - HZ0), (HX0 - WALL / 2, PIT + H / 2, (HZ0 + HZ1) / 2), "concrete")
    S((WALL, H, HZ1 - HZ0), (HX1 + WALL / 2, PIT + H / 2, (HZ0 + HZ1) / 2), "concrete")
    # pit: floor, front wall below floor 0, soil around it (never inside the pit)
    S((wx1 - wx0, 0.3, wz1 - wz0), (cx, PIT - 0.15, (wz0 + wz1) / 2), "concrete")
    S((wx1 - wx0, -0.24 - PIT, WALL), (cx, (PIT - 0.24) / 2, HZ1 + WALL / 2), "concrete")
    st, sb = -0.24, PIT - 0.9
    sh, sy = st - sb, (st + sb) / 2
    S((wx0 - BX0, sh, BZ1 - (wz0 - 0.6)), ((BX0 + wx0) / 2, sy, (BZ1 + wz0 - 0.6) / 2), "earth")
    S((BX1 - wx1, sh, BZ1 - (wz0 - 0.6)), ((BX1 + wx1) / 2, sy, (BZ1 + wz0 - 0.6) / 2), "earth")
    S((wx1 - wx0, sh, BZ1 - wz1), (cx, sy, (BZ1 + wz1) / 2), "earth")
    S((wx1 - wx0, sh, 0.6), (cx, sy, wz0 - 0.3), "earth")
    S((wx1 - wx0, PIT - 0.3 - sb, wz1 - wz0), (cx, (PIT - 0.3 + sb) / 2, (wz0 + wz1) / 2), "earth")
    # pit equipment: spring buffers on pedestals, ladder, stop switch, light (the kit's pit module: wiring.py)
    for bx, bz, r, h in ((CAR_X - 0.45, CAR_Z, 0.09, 0.42), (CAR_X + 0.45, CAR_Z, 0.09, 0.42), (CW_X, CW_Z, 0.08, 0.36)):
        S((0.3, 0.25, 0.3), (bx, PIT + 0.125, bz), "paint")
        S((0.22, 0.02, 0.22), (bx, PIT + 0.26, bz), "dark")
        for k in range(7):
            vis.cyl(b, n, r, 0.025, (bx, PIT + 0.29 + k * h / 7, bz), "y", "red", "buffer_car" if (k == 3 and bx < CAR_X) else None)
        vis.cyl(b, n, r * 0.45, h, (bx, PIT + 0.27 + h / 2, bz), "y", "dark")
        vis.cyl(b, n, r * 1.1, 0.03, (bx, PIT + 0.29 + h, bz), "y", "rubber")
    for k in range(7):
        S((0.4, 0.03, 0.03), (HX0 + 0.3, PIT + 0.3 + k * 0.28, HZ1 - 0.15), "rail")
    S((0.04, 2.2, 0.04), (HX0 + 0.1, PIT + 1.1, HZ1 - 0.15), "rail"); S((0.04, 2.2, 0.04), (HX0 + 0.5, PIT + 1.1, HZ1 - 0.15), "rail")
    S((0.12, 0.18, 0.08), (HX1 - 0.1, PIT + 1.2, HZ1 - 0.05), "red")
    S((0.22, 0.08, 0.06), (HX1 - 0.25, PIT + 1.6, HZ0 + 0.04), "light", "pit_light")
    # floors: slab section, lobby floor finish, front wall with the door opening, lobby walls, columns
    for f in range(FLOORS + 1):
        y = f * FH
        top = y - 0.02
        S((wx0 - BX0, 0.22, BZ1 - wz0 + 0.6), ((BX0 + wx0) / 2, top - 0.11, (BZ1 + wz0 - 0.6) / 2), "slab")
        S((BX1 - wx1, 0.22, BZ1 - wz0 + 0.6), ((BX1 + wx1) / 2, top - 0.11, (BZ1 + wz0 - 0.6) / 2), "slab")
        S((wx1 - wx0, 0.22, BZ1 - wz1), (cx, top - 0.11, (BZ1 + wz1) / 2), "slab")
        S((BX1 - BX0, 0.02, BZ1 - wz1), ((BX0 + BX1) / 2, top + 0.01, (BZ1 + wz1) / 2), "tile")
        if f == FLOORS:
            break
        zc = HZ1 + WALL / 2
        h = FH - 0.22
        S((-0.4 - wx0, h, WALL), ((wx0 - 0.4) / 2, y + h / 2, zc), "concrete")
        S((wx1 - 0.4, h, WALL), ((wx1 + 0.4) / 2, y + h / 2, zc), "concrete")
        S((0.8, h - 2.1, WALL), (0, y + 2.1 + (h - 2.1) / 2, zc), "concrete")
        # landing entrance: frame, landing door header/track inside the hoistway, sill, button, indicator
        S((0.05, 2.15, 0.06), (-0.425, y + 1.075, HZ1 + WALL + 0.03), "frame"); S((0.05, 2.15, 0.06), (0.425, y + 1.075, HZ1 + WALL + 0.03), "frame")
        S((0.9, 0.05, 0.06), (0, y + 2.125, HZ1 + WALL + 0.03), "frame")
        S((1.75, 0.16, 0.06), (0.45, y + 2.28, LANDING_Z + 0.01), "dark")
        S((1.75, 0.03, 0.1), (0.45, y + 0.015, LANDING_Z + 0.01), "rail", f"sill{f}")
        S((0.08, 0.2, 0.06), (-0.6, y + 2.15, LANDING_Z - 0.02), "dark", f"closer{f}")
        S((0.08, 0.16, 0.02), (0.62, y + 1.1, HZ1 + WALL + 0.01), "steel")
        S((0.24, 0.08, 0.02), (0, y + 2.3, HZ1 + WALL + 0.01), "dark")
        # lobby: side walls, back wall with two apartment doors, ceiling light, columns; room walls beside the hoistway
        S((0.15, h, BZ1 - wz0 + 0.6), (BX0 + 0.075, y + h / 2, (BZ1 + wz0 - 0.6) / 2), "block")
        S((0.15, h, BZ1 - wz0 + 0.6), (BX1 - 0.075, y + h / 2, (BZ1 + wz0 - 0.6) / 2), "block")
        S((BX1 - BX0, h, 0.15), ((BX0 + BX1) / 2, y + h / 2, BZ1 - 0.075), "block")
        S((BX1 - BX0, h, 0.15), ((BX0 + BX1) / 2, y + h / 2, wz0 - 0.6 + 0.075), "block")
        S((wx0 - BX0 - 0.15, h, 0.12), ((BX0 + 0.15 + wx0) / 2, y + h / 2, wz1), "block")
        S((BX1 - 0.15 - wx1, h, 0.12), ((BX1 - 0.15 + wx1) / 2, y + h / 2, wz1), "block")
        for dx in (-1.6, 2.4):
            S((0.9, 2.05, 0.05), (dx, y + 1.025, BZ1 - 0.17), "wood")
        S((0.6, 0.04, 0.3), (0.4, y + FH - 0.26, 2.6), "light")
        for px in (BX0 + 0.35, BX1 - 0.35):
            S((0.4, h, 0.4), (px, y + h / 2, BZ1 - 0.35), "concrete")
    # guide rails (T profile: flange on the brackets, blade towards the car) and brackets every floor
    rail_h = MR - 0.3 - (PIT + 0.05)
    ry = PIT + 0.05 + rail_h / 2
    for rx, sgn in ((CAR_RAIL_X[0], 1), (CAR_RAIL_X[1], -1)):
        S((0.012, rail_h, 0.09), (rx - sgn * 0.006, ry, CAR_Z), "rail")
        S((0.065, rail_h, 0.016), (rx + sgn * 0.032, ry, CAR_Z), "rail", "car_rail" if sgn > 0 else None)
        wall = HX0 if sgn > 0 else HX1
        for f in range(FLOORS + 1):
            yb = f * FH + 1.4
            S((abs(rx - wall), 0.12, 0.012), ((rx + wall) / 2, yb, CAR_Z - 0.06), "paint")
            S((abs(rx - wall), 0.012, 0.12), ((rx + wall) / 2, yb - 0.06, CAR_Z), "paint")
            S((0.03, 0.06, 0.13), (rx - sgn * 0.02, yb, CAR_Z), "dark")
    for rx in CW_RAIL_X:
        S((0.08, rail_h, 0.01), (rx, ry, CW_Z - 0.035), "rail")
        S((0.016, rail_h, 0.06), (rx, ry, CW_Z), "rail")
        for f in range(FLOORS + 1):
            S((0.08, 0.1, abs(CW_Z - 0.04 - HZ0)), (rx, f * FH + 1.4, (CW_Z - 0.04 + HZ0) / 2), "paint")
    S((0.5, 0.04, 0.5), (HX0 + 0.45, MR + 0.02, HZ0 + 0.45), "vent")
    # machine room on top of the hoistway walls: floor slab, walls, roof, door, window, light, hoisting beam
    mx0, mx1, mz0, mz1 = wx0 - 0.4, wx1 + 0.6, wz0 - 0.2, wz1 + 0.5
    S((mx1 - mx0, 0.3, mz1 - mz0), ((mx0 + mx1) / 2, MR - 0.15, (mz0 + mz1) / 2), "slab")
    S((mx1 - mx0, MRH, WALL), ((mx0 + mx1) / 2, MR + MRH / 2, mz0 + WALL / 2), "concrete")
    S((WALL, MRH, mz1 - mz0), (mx0 + WALL / 2, MR + MRH / 2, (mz0 + mz1) / 2), "concrete")
    S((WALL, MRH, mz1 - mz0), (mx1 - WALL / 2, MR + MRH / 2, (mz0 + mz1) / 2), "concrete")
    S((mx1 - mx0, MRH, WALL), ((mx0 + mx1) / 2, MR + MRH / 2, mz1 - WALL / 2), "concrete")
    S((mx1 - mx0, 0.22, mz1 - mz0), ((mx0 + mx1) / 2, MR + MRH + 0.11, (mz0 + mz1) / 2), "slab")
    S((0.9, 2.0, 0.05), (mx1 - 1.0, MR + 1.0, mz1 - WALL - 0.03), "frame")
    S((0.7, 0.4, 0.05), (mx0 + 0.9, MR + 1.9, mz0 + WALL + 0.03), "vent")
    S((0.5, 0.05, 0.12), (cx, MR + MRH - 0.03, 0), "light")
    S((0.12, 0.2, mz1 - mz0 - 2 * WALL), (CAR_X, MR + MRH - 0.1, (mz0 + mz1) / 2), "paint")
    # machine: steel beams on the slab, rubber pads, bedplate
    zA, zB = SHEAVE[2] - 0.35, MOTOR_Z + 0.2
    for bz in (zA, zB):
        S((HX1 - HX0 + 0.4, 0.16, 0.1), (cx, MR + 0.08, bz), "paint")
    for px in (SHEAVE[0] - 0.2, GEARBOX[0] + 0.3):
        for pz in (zA, zB):
            S((0.12, 0.04, 0.12), (px, MR + 0.18, pz), "rubber")
    bx0, bx1 = SHEAVE[0] - 0.32, GEARBOX[0] + 0.4
    S((bx1 - bx0, 0.08, zB - zA + 0.2), ((bx0 + bx1) / 2, MR + 0.24, (zA + zB) / 2), "paint")
    base = MR + 0.28
    # worm gearbox: housing, round cover over the bronze wheel, worm housing, oil sight; outboard sheave bearing
    S((0.46, SHEAVE[1] - 0.1 - base, 0.62), (GEARBOX[0], (SHEAVE[1] - 0.1 + base) / 2, SHEAVE[2]), "green", "gearbox")
    vis.cyl(b, n, 0.36, 0.44, (GEARBOX[0], SHEAVE[1], SHEAVE[2]), "x", "green")
    vis.cyl(b, n, 0.05, 0.47, (GEARBOX[0], SHEAVE[1], SHEAVE[2]), "x", "dark")
    vis.cyl(b, n, 0.11, DRUM_Z - 0.1 - SHEAVE[2], (GEARBOX[0], ROTOR[1], (DRUM_Z - 0.1 + SHEAVE[2]) / 2), "z", "green")
    vis.cyl(b, n, 0.025, 0.02, (GEARBOX[0] + 0.235, ROTOR[1] + 0.05, SHEAVE[2]), "x", "light")
    S((0.12, SHEAVE[1] - base, 0.3), (SHEAVE[0] - 0.22, (SHEAVE[1] + base) / 2, SHEAVE[2]), "green")
    vis.cyl(b, n, 0.08, 0.14, (SHEAVE[0] - 0.22, SHEAVE[1], SHEAVE[2]), "x", "green")
    # brake: two vertical arms pivoted low, spring rod across the top, magnet on top, base block
    for sx in (-1, 1):
        ax = ROTOR[0] + sx * (DRUM_R + 0.075)
        S((0.04, 0.52, 0.06), (ax, ROTOR[1] - 0.04, DRUM_Z), "paint")
        vis.cyl(b, n, 0.02, 0.1, (ax, ROTOR[1] - 0.28, DRUM_Z), "z", "dark")
    S((0.46, ROTOR[1] - 0.3 - base, 0.14), (ROTOR[0], (ROTOR[1] - 0.3 + base) / 2, DRUM_Z), "paint")
    vis.cyl(b, n, 0.012, 0.6, (ROTOR[0], ROTOR[1] + 0.2, DRUM_Z), "x", "steel")
    for sx in (-1, 1):
        for k in range(6):
            vis.cyl(b, n, 0.03, 0.008, (ROTOR[0] + sx * (0.255 + k * 0.012), ROTOR[1] + 0.2, DRUM_Z), "x", "red")
    S((0.2, 0.14, 0.14), (ROTOR[0], ROTOR[1] + 0.3, DRUM_Z), "dark", "brake_magnet")
    # motor: housing with cooling ribs, feet, encoder cap (terminal box that opens: wiring.py)
    ml = 0.52
    vis.cyl(b, n, 0.2, ml, (ROTOR[0], ROTOR[1], MOTOR_Z), "z", "motor", "motor")
    for k in range(9):
        vis.cyl(b, n, 0.215, 0.012, (ROTOR[0], ROTOR[1], MOTOR_Z - ml / 2 + 0.05 + k * 0.053), "z", "motor")
    S((0.36, ROTOR[1] - 0.1 - base, 0.4), (ROTOR[0], (ROTOR[1] - 0.1 + base) / 2, MOTOR_Z), "motor")
    vis.cyl(b, n, 0.08, 0.06, (ROTOR[0], ROTOR[1], MOTOR_Z + ml / 2 + 0.03), "z", "dark")
    # controller cabinet, kit and every cable: elevsim/wiring.py
    # governor stand and switch; deflector hangers under the slab; tension pulley frame in the pit
    S((0.3, 0.4, 0.14), (GOV[0], MR + 0.2, GOV[2] - 0.12), "paint")
    S((0.1, 0.12, 0.08), (GOV[0] + 0.2, MR + 0.3, GOV[2] - 0.12), "dark")
    for dx in (-0.12, 0.12):
        S((0.06, 0.36, 0.06), (DEFL[0] + dx, DEFL[1] + 0.18, DEFL[2]), "paint")
    S((0.4, 0.12, 0.14), (GOV_PIT[0], PIT + 0.06, GOV_PIT[2] - 0.12), "paint")
    S((0.04, 0.5, 0.04), (GOV_PIT[0], PIT + 0.35, GOV_PIT[2] - 0.12), "paint")
    # rope holes in the machine-room slab
    S((0.3, 0.31, 0.12), (CAR_X, MR - 0.15, CAR_Z), "dark"); S((0.3, 0.31, 0.12), (CAR_X, MR - 0.15, CW_Z), "dark")
    S((0.1, 0.31, 0.1), (GOV[0] - GOV_R, MR - 0.15, GOV[2]), "dark"); S((0.1, 0.31, 0.1), (GOV[0] + GOV_R, MR - 0.15, GOV[2]), "dark")


def build_car(vis, car, y0):
    """Car sling (stiles, crosshead, safety plank), roller guides, platform, cab, car-top items, door operator."""
    b, n = car, "car"
    B = lambda size, pos, c, tag=None: vis.box(b, n, size, (pos[0], pos[1] + y0, pos[2]), c, tag)
    C = lambda r, h, pos, ax, c, tag=None: vis.cyl(b, n, r, h, (pos[0], pos[1] + y0, pos[2]), ax, c, tag)
    x0, x1 = CAR_X - CAR_W / 2, CAR_X + CAR_W / 2
    z0, z1 = CAR_FRONT - CAR_D, CAR_FRONT
    for sx in (x0 - 0.1, x1 + 0.1):
        B((0.08, 3.25, 0.16), (sx, 1.42, CAR_Z), "paint")
    B((x1 - x0 + 0.36, 0.2, 0.16), (CAR_X, 2.98, CAR_Z), "paint", "crosshead")
    B((x1 - x0 + 0.36, 0.2, 0.18), (CAR_X, -0.26, CAR_Z), "paint", "plank")
    for sx in (x0 - 0.1, x1 + 0.1):
        B((0.12, 0.14, 0.14), (sx + (0.06 if sx < CAR_X else -0.06), -0.26, CAR_Z), "dark")
    for i, (rx, sgn, gy) in enumerate([(CAR_RAIL_X[0], 1, 3.12), (CAR_RAIL_X[1], -1, 3.12), (CAR_RAIL_X[0], 1, -0.42), (CAR_RAIL_X[1], -1, -0.42)]):
        B((0.1, 0.18, 0.22), (rx + sgn * 0.13, gy, CAR_Z), "dark", f"guide{i}")
        C(0.04, 0.03, (rx + sgn * 0.105, gy, CAR_Z), "z", "rubber")
        C(0.04, 0.03, (rx + sgn * 0.035, gy, CAR_Z - 0.05), "x", "rubber")
        C(0.04, 0.03, (rx + sgn * 0.035, gy, CAR_Z + 0.05), "x", "rubber")
    B((0.3, 0.03, 0.14), (CAR_X, 3.1, CAR_Z), "steel", "hitch")
    for k in range(4):
        hx = CAR_X - 0.045 + k * 0.03
        C(0.006, 0.25, (hx, 3.2, CAR_Z), "y", "steel")
        C(0.016, 0.1, (hx, 3.15, CAR_Z), "y", "red")
    B((CAR_W + 0.06, 0.14, CAR_D + 0.06), (CAR_X, -0.07, (z0 + z1) / 2), "dark")
    B((CAR_W, 0.02, CAR_D), (CAR_X, 0.01, (z0 + z1) / 2), "tile")
    B((0.04, CAB_H, CAR_D), (x0 + 0.02, CAB_H / 2, (z0 + z1) / 2), "car")
    B((0.04, CAB_H, CAR_D), (x1 - 0.02, CAB_H / 2, (z0 + z1) / 2), "car")
    B((CAR_W, CAB_H, 0.04), (CAR_X, CAB_H / 2, z0 + 0.02), "car")
    B((x1 - 0.4, CAB_H, 0.04), ((0.4 + x1) / 2, CAB_H / 2, z1 - 0.02), "car")
    B((-0.4 - x0, CAB_H, 0.04), ((x0 - 0.4) / 2, CAB_H / 2, z1 - 0.02), "car")
    B((CAR_W + 0.06, 0.1, CAR_D + 0.06), (CAR_X, CAB_H + 0.05, (z0 + z1) / 2), "cabin")
    B((0.8, 0.02, 0.3), (CAR_X, CAB_H - 0.01, (z0 + z1) / 2), "light")
    B((CAR_W - 0.2, 0.04, 0.03), (CAR_X, 0.9, z0 + 0.07), "steel")
    B((0.2, 0.9, 0.02), (x0 + 0.05, 1.2, z1 - 0.3), "steel")
    for px, pz in ((x0 + 0.05, z0 + 0.05), (x1 - 0.05, z0 + 0.05), (x0 + 0.05, z1 - 0.35), (x1 - 0.05, z1 - 0.35)):
        B((0.03, 0.7, 0.03), (px, CAB_H + 0.45, pz), "rail")
    B((CAR_W - 0.1, 0.03, 0.03), (CAR_X, CAB_H + 0.8, z0 + 0.05), "rail")
    B((0.03, 0.03, CAR_D - 0.4), (x0 + 0.05, CAB_H + 0.8, (z0 + z1 - 0.3) / 2), "rail")
    B((0.03, 0.03, CAR_D - 0.4), (x1 - 0.05, CAB_H + 0.8, (z0 + z1 - 0.3) / 2), "rail")
    # car-top inspection box, AT40 controller and the kit car module open: wiring.py
    # door operator over the front: header, track, SIDOOR M3 motor + gear, belt, idler
    B((CAR_W, 0.2, 0.1), (CAR_X, 2.55, z1 - 0.03), "dark")
    B((CAR_W - 0.1, 0.03, 0.04), (CAR_X, 2.4, DOOR_Z - 0.02), "rail", "door_rail")
    C(0.0315, 0.151, (PULLEY[0], 2.72, DOOR_Z - 0.06 - 0.118), "z", "motor", "m3")
    B((0.085, 0.098, 0.085), (PULLEY[0], 2.72, DOOR_Z - 0.06), "dark")
    L = PULLEY[0] + 0.45
    B((L, 0.012, 0.03), ((PULLEY[0] - 0.45) / 2, PULLEY[1] + 0.05, DOOR_Z + 0.02), "belt", "belt")
    B((L, 0.012, 0.03), ((PULLEY[0] - 0.45) / 2, PULLEY[1] - 0.05, DOOR_Z + 0.02), "belt")
    C(0.05, 0.05, (-0.45, PULLEY[1], DOOR_Z), "z", "steel")
    # governor rope clamp (safety lever) from the left stile
    B((abs(GOV_ARM[0] - (x0 - 0.1)) + 0.05, 0.04, 0.04), (((x0 - 0.1) + GOV_ARM[0]) / 2, GOV_ARM[1], GOV_ARM[2]), "rail", "gov_arm")
    B((0.06, 0.06, abs(GOV_ARM[2] - CAR_Z)), (x0 - 0.1, GOV_ARM[1], (GOV_ARM[2] + CAR_Z) / 2), "rail")
    B((0.1, 0.1, 0.1), (x0 + 0.2, -0.38, z0 + 0.15), "dark", "travel_hook")


def build_cw(vis, cw):
    p = cw.GetPos()
    X, Y, Z = p.x, p.y, p.z
    B = lambda size, pos, c, tag=None: vis.box(cw, "cw", size, (X + pos[0], Y + pos[1], Z + pos[2]), c, tag)
    h = CW_H
    for sx in (-0.47, 0.47):
        B((0.06, h + 0.3, 0.14), (sx, 0, 0), "paint")
    B((1.0, 0.12, 0.14), (0, h / 2 + 0.09, 0), "paint", "cw")
    B((1.0, 0.12, 0.14), (0, -h / 2 - 0.09, 0), "paint")
    for k in range(18):
        B((0.86, 0.09, 0.12), (0, -h / 2 + 0.06 + k * 0.105, 0), "cw")
    for sx in (-1, 1):
        for sy in (-1, 1):
            B((0.08, 0.1, 0.1), (sx * 0.52, sy * (h / 2 + 0.12), 0), "dark")
    B((0.3, 0.03, 0.12), (0, h / 2 + 0.16, 0), "steel")
    for k in range(4):
        vis.cyl(cw, "cw", 0.006, 0.22, (X - 0.045 + k * 0.03, Y + h / 2 + 0.27, Z), "y", "steel")


def build_door(vis, door, y0):
    vis.box(door, "door", (0.84, 2.12, 0.04), (0, 1.08 + y0, DOOR_Z), "door", "door")
    vis.box(door, "door", (0.84, 0.12, 0.03), (0, 2.3 + y0, DOOR_Z), "steel", "hanger")
    vis.box(door, "door", (0.05, 0.03, 0.05), (0.15, 2.3 + y0, DOOR_Z + 0.04), "kit", "kit_acc_door")
    vis.box(door, "door", (0.04, 0.3, 0.04), (-0.3, 2.0 + y0, DOOR_Z + 0.04), "dark")


def build_rotor(vis, rotor):
    c = ROTOR
    vis.cyl(rotor, "rotor", 0.03, MOTOR_Z - SHEAVE[2], (c[0], c[1], (MOTOR_Z + SHEAVE[2]) / 2), "z", "steel")
    vis.cyl(rotor, "rotor", DRUM_R, 0.12, (c[0], c[1], DRUM_Z), "z", "steel", "drum")
    vis.spokes(rotor, "rotor", (c[0], c[1], DRUM_Z), DRUM_R, 0.12, "z", 2)
    vis.cyl(rotor, "rotor", 0.07, 0.04, (c[0], c[1], MOTOR_Z + 0.31), "z", "dark", "fan")
    vis.spokes(rotor, "rotor", (c[0], c[1], MOTOR_Z + 0.31), 0.07, 0.045, "z", 1, "kit")


def build_sheave(vis, sheave):
    c = SHEAVE
    for dx in (-0.08, 0.08):
        vis.cyl(sheave, "sheave", SHEAVE_R + 0.02, 0.03, (c[0] + dx, c[1], c[2]), "x", "steel", "sheave" if dx < 0 else None)
    for k in range(3):
        vis.cyl(sheave, "sheave", SHEAVE_R + 0.008, 0.01, (c[0] - 0.03 + k * 0.03, c[1], c[2]), "x", "steel")
    vis.cyl(sheave, "sheave", SHEAVE_R - 0.004, 0.13, c, "x", "dark")
    vis.spokes(sheave, "sheave", (c[0] - 0.1, c[1], c[2]), SHEAVE_R, 0.02, "x", 3)
    vis.cyl(sheave, "sheave", 0.06, 0.62, (c[0] + 0.12, c[1], c[2]), "x", "steel")


def build_wheel(vis, body, name, centre, r, width, axis, n_spokes, tag=None, color="steel"):
    vis.cyl(body, name, r, width, centre, axis, color, tag)
    vis.spokes(body, name, centre, r, width, axis, n_spokes)
