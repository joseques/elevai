"""Building slice and equipment layout, shared by the Chrono model (visual shapes) and the exporter.

All positions are global metres: y up, floor 0 sill at y=0, x across the hoistway (door opens to +x),
z from the back wall (-) to the landing (+). Bodies start with identity rotation, so a shape's
local position is its global position minus the body's starting position.
"""
import math
import pychrono as chrono

FH, FLOORS = 3.2, 6
TOP = FLOORS * FH + 1.5            # headroom: matches HOIST["headroom_y"]
PIT = -1.6
MR = TOP + 0.4                      # machine-room floor
MY = MR + 0.15
MRH = 2.6
HX0, HX1, HZ0, HZ1 = -1.45, 3.15, -1.4, 1.05

SHEAVE_R = 0.3
SHEAVE = (1.25, MY + 0.85, -0.4)                 # traction sheave centre, axis z
ROTOR = (2.05, MY + 0.55, -0.95)                 # motor rotor centre, axis x
DRUM_X = 1.65                                    # brake drum on the rotor shaft
DRUM_R = 0.16
GEARBOX = (1.25, MY + 0.75, -0.95)
DEFL_R = 0.15
DEFL = (2.35, MR - 0.35, -0.65)                  # deflector sheave, axis z
GOV_R = 0.15
GOV = (-1.0, MR + 0.5, 0.3)                      # overspeed governor sheave
GOV_PIT = (-1.0, PIT + 0.5, 0.3)                 # governor tension pulley
CAR_HITCH = (SHEAVE[0] - SHEAVE_R, 2.67, -0.4)   # car-local rope hitch (vertical under the sheave)
CW_X, CW_Z = 2.5, -0.9
CW_H = 1.6
CW_HITCH = (0.0, CW_H / 2, 0.25)                 # cw-local hitch, towards the deflector
GOV_ARM = (GOV[0] - GOV_R, 1.2, 0.3)             # car-local point where the governor rope is clamped
DOOR_Z = 0.86
LANDING_Z = 0.95
PULLEY = (1.45, 2.52, DOOR_Z)                    # car-local door belt pulley (M3 output)
ROLLERS = [(-0.28, 2.42, DOOR_Z), (0.28, 2.42, DOOR_Z)]   # door-local hanger rollers
ROLLER_R = 0.025

# colours (r, g, b in 0..1)
def _c(h): return ((h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255)
COL = dict(concrete=_c(0x9a968f), slab=_c(0x77736d), block=_c(0xd9d0c1), earth=_c(0x6b4e37), corridor=_c(0xcfc6b4),
           frame=_c(0x8a9097), vent=_c(0x3a3f46), light=_c(0xfff2b0), steel=_c(0xb9bec4), rail=_c(0x55595f),
           dark=_c(0x2b2e33), car=_c(0xd8d3c9), door=_c(0xc9ccd0), landing=_c(0x9aa3ad), kit=_c(0xf5c400),
           belt=_c(0x1d1f22), cw=_c(0x4a4f57), motor=_c(0x2f5d8a), stripe=_c(0xf4f2ee), at40=_c(0x3c8dbc))
STRUCT = {"concrete", "slab", "block", "earth", "corridor", "frame", "vent", "light"}


class Visuals:
    """Adds Chrono visual shapes to bodies and keeps a plain record of them for the web exporter."""

    def __init__(self):
        self.shapes = {}     # body name -> list of dicts

    def _add(self, body, name, shape, rec, pos, rot):
        p0 = body.GetPos()
        local = chrono.ChVector3d(pos[0] - p0.x, pos[1] - p0.y, pos[2] - p0.z)
        shape.SetColor(chrono.ChColor(*COL[rec["c"]]))
        body.AddVisualShape(shape, chrono.ChFramed(local, rot))
        rec["p"] = [round(local.x, 4), round(local.y, 4), round(local.z, 4)]
        self.shapes.setdefault(name, []).append(rec)

    def box(self, body, name, size, pos, color, tag=None):
        sh = chrono.ChVisualShapeBox(*size)
        self._add(body, name, sh, dict(t="box", s=[round(v, 4) for v in size], c=color, tag=tag), pos, chrono.QUNIT)

    def cyl(self, body, name, r, h, pos, axis, color, tag=None):
        """Cylinder of radius r and length h along axis 'x', 'y' or 'z' (Chrono cylinders run along local Z)."""
        rot = {"z": chrono.QUNIT, "x": chrono.QuatFromAngleY(math.pi / 2), "y": chrono.QuatFromAngleX(-math.pi / 2)}[axis]
        sh = chrono.ChVisualShapeCylinder(r, h)
        self._add(body, name, sh, dict(t="cyl", r=round(r, 4), h=round(h, 4), a=axis, c=color, tag=tag), pos, rot)

    def spokes(self, body, name, centre, r, length, axis, n, color="stripe"):
        """Flat bars across a rotating disc, so its turning is visible."""
        for k in range(n):
            a = k * math.pi / n
            # a bar rotated by a: stored as a box with its own angle so the exporter keeps it exact
            sh = chrono.ChVisualShapeBox(2 * r * 0.85, 0.035, length * 1.04) if axis == "z" else chrono.ChVisualShapeBox(length * 1.04, 2 * r * 0.85, 0.035)
            rot = chrono.QuatFromAngleZ(a) if axis == "z" else chrono.QuatFromAngleX(a)
            sh.SetColor(chrono.ChColor(*COL[color]))
            p0 = body.GetPos()
            local = chrono.ChVector3d(centre[0] - p0.x, centre[1] - p0.y, centre[2] - p0.z)
            body.AddVisualShape(sh, chrono.ChFramed(local, rot))
            dims = [2 * r * 0.85, 0.035, length * 1.04] if axis == "z" else [length * 1.04, 2 * r * 0.85, 0.035]
            self.shapes.setdefault(name, []).append(dict(t="box", s=[round(v, 4) for v in dims], c=color, tag=None,
                                                         p=[round(local.x, 4), round(local.y, 4), round(local.z, 4)],
                                                         q=[round(v, 5) for v in (rot.e0, rot.e1, rot.e2, rot.e3)]))


def build_static(vis, ground):
    """The building slice and every fixed piece of equipment, all on the ground body."""
    b, n = ground, "ground"
    S = lambda size, pos, c, tag=None: vis.box(b, n, size, pos, c, tag)
    cx, cz = (HX0 + HX1) / 2, (HZ0 + HZ1) / 2
    # hoistway shell
    S((HX1 - HX0 + 0.4, MR - PIT + 0.2, 0.2), (cx, (MR + PIT) / 2, HZ0 - 0.1), "concrete")
    S((0.2, MR - PIT + 0.2, HZ1 - HZ0), (HX0 - 0.1, (MR + PIT) / 2, cz), "concrete")
    S((0.2, MR - PIT + 0.2, HZ1 - HZ0), (HX1 + 0.1, (MR + PIT) / 2, cz), "concrete")
    # pit
    S((HX1 - HX0, 0.2, HZ1 - HZ0), (cx, PIT - 0.1, cz), "concrete")
    S((14, 2.0, 9), (1.0, PIT - 1.2, 1.0), "earth")
    vis.cyl(b, n, 0.09, 0.6, (CAR_HITCH[0] - 0.55, PIT + 0.3, -0.1), "y", "steel", "buffer_car")
    vis.cyl(b, n, 0.09, 0.6, (CAR_HITCH[0] + 0.05, PIT + 0.3, -0.1), "y", "steel")
    vis.cyl(b, n, 0.07, 0.45, (CW_X, PIT + 0.22, CW_Z), "y", "steel")
    for k in range(5):
        S((0.4, 0.03, 0.03), (HX0 + 0.35, PIT + 0.3 + k * 0.3, 0.6), "rail")
    S((0.03, 1.6, 0.03), (HX0 + 0.15, PIT + 0.8, 0.6), "rail"); S((0.03, 1.6, 0.03), (HX0 + 0.55, PIT + 0.8, 0.6), "rail")
    S((0.2, 0.08, 0.06), (HX1 - 0.2, PIT + 1.3, HZ0 + 0.05), "light", "pit_light")
    S((0.2, 0.1, 0.14), (1.5, PIT + 0.06, CW_Z), "kit", "kit_pit")
    # floors
    for f in range(FLOORS + 1):
        y = f * FH
        S((4.0, 0.25, 11), (HX0 - 2.2, y - 0.12, 1.0), "slab"); S((3.0, 0.25, 11), (HX1 + 1.7, y - 0.12, 1.0), "slab")
        S((HX1 - HX0 + 0.4, 0.25, 5.0), (cx, y - 0.12, HZ1 + 2.6), "corridor")
        S((HX1 - HX0 + 0.4, 0.25, 2.0), (cx, y - 0.12, HZ0 - 1.2), "slab")
        if f == FLOORS:
            continue
        S((HX0 + 0.4 + 1.65, 2.3, 0.18), ((HX0 - 0.6) / 2 - 0.1, y + 1.15, HZ1), "block")
        S((HX1 + 0.2 - 0.4, 2.3, 0.18), ((0.4 + HX1 + 0.2) / 2, y + 1.15, HZ1), "block")
        S((HX1 - HX0 + 0.4, FH - 2.3, 0.18), (cx, y + 2.3 + (FH - 2.3) / 2, HZ1), "block")
        S((0.06, 2.25, 0.08), (-0.43, y + 1.12, HZ1 + 0.1), "frame"); S((0.06, 2.25, 0.08), (0.43, y + 1.12, HZ1 + 0.1), "frame")
        S((0.92, 0.06, 0.08), (0, y + 2.27, HZ1 + 0.1), "frame")
        S((0.15, FH - 0.25, 5.0), (HX0 - 3.0, y + FH / 2 - 0.12, HZ1 + 2.6), "block")
        S((0.15, FH - 0.25, 5.0), (HX1 + 2.5, y + FH / 2 - 0.12, HZ1 + 2.6), "block")
        S((0.9, 2.1, 0.06), (HX1 + 1.6, y + 1.05, HZ1 + 0.05), "frame")
        S((0.08, 0.14, 0.03), (0.65, y + 1.1, HZ1 + 0.1), "steel")
        S((1.7, 0.04, 0.12), (0.4, y + 0.02, 0.92), "rail", f"sill{f}")
        S((0.08, 0.22, 0.08), (-0.75, y + 2.0, LANDING_Z), "dark", f"closer{f}")
    # guide rails and brackets
    S((0.06, TOP - PIT, 0.06), (-1.2, (TOP + PIT) / 2, -0.1), "rail"); S((0.06, TOP - PIT, 0.06), (2.0, (TOP + PIT) / 2, -0.1), "rail")
    S((0.05, TOP - PIT, 0.05), (CW_X - 0.3, (TOP + PIT) / 2, CW_Z), "rail"); S((0.05, TOP - PIT, 0.05), (CW_X + 0.3, (TOP + PIT) / 2, CW_Z), "rail")
    for f in range(FLOORS + 1):
        S((0.25, 0.05, 0.05), (-1.32, f * FH + 1.6, -0.1), "rail"); S((0.9, 0.05, 0.05), (CW_X, f * FH + 1.6, -1.25), "rail")
    S((0.6, 0.05, 0.6), (-0.6, MR - 0.02, -0.6), "vent")
    # machine room
    W, D = HX1 - HX0 + 2.4, HZ1 - HZ0 + 2.4
    S((W, 0.3, D), (cx, MR, cz), "slab")
    S((W, MRH, 0.2), (cx, MR + MRH / 2, HZ0 - 1.3), "concrete")
    S((0.2, MRH, D), (HX0 - 1.3, MR + MRH / 2, cz), "concrete")
    S((0.2, MRH, D), (HX1 + 1.3, MR + MRH / 2, cz), "concrete")
    S((W, MRH, 0.2), (cx, MR + MRH / 2, HZ1 + 1.3), "concrete")
    S((W, 0.25, D), (cx, MR + MRH + 0.1, cz), "slab")
    S((0.9, 2.0, 0.06), (HX1, MR + 1.15, HZ1 + 1.18), "frame")
    S((0.7, 0.35, 0.06), (HX0 + 0.3, MR + 2.0, HZ0 - 1.18), "vent")
    S((0.5, 0.05, 0.12), (1.0, MR + MRH - 0.05, 0), "light")
    # machine: bedplate, gearbox, motor housing (the rotor and drum inside are their own body)
    S((1.5, 0.12, 0.6), (SHEAVE[0] + 0.45, MY + 0.2, -0.95), "rail")
    S((0.55, 0.55, 0.45), GEARBOX, "dark", "gearbox")
    vis.cyl(b, n, 0.2, 0.5, (ROTOR[0], ROTOR[1], ROTOR[2]), "x", "motor", "motor")
    S((0.12, 0.5, 0.1), (DRUM_X, MY + 0.3, -0.95), "dark")            # brake stand
    S((0.12, 0.55, 0.12), (SHEAVE[0], MY + 0.5, -0.4), "dark")        # sheave pedestal
    # controller, main switch and the kit's base unit + controller tap + hoist clamp
    S((0.7, 1.4, 0.35), (-0.7, MR + 0.85, HZ0 - 0.95), "dark", "controller")
    S((0.3, 0.4, 0.15), (-1.6, MR + 1.2, HZ0 - 1.1), "dark")
    S((0.2, 0.14, 0.06), (-0.7, MR + 0.75, HZ0 - 0.75), "kit", "kit_tap")
    S((0.34, 0.24, 0.1), (0.1, MR + 1.45, HZ0 - 1.12), "kit", "kit_base")
    vis.cyl(b, n, 0.008, 0.22, (0.22, MR + 1.68, HZ0 - 1.12), "y", "dark", "kit_base_ant")
    vis.cyl(b, n, 0.05, 0.07, (ROTOR[0] + 0.3, MY + 0.35, -0.95), "x", "kit", "kit_clamp")
    # governor stand and deflector bracket
    S((0.12, 0.3, 0.12), (GOV[0], MR + 0.3, GOV[2]), "dark")
    S((0.12, 0.35, 0.12), (DEFL[0], DEFL[1] + 0.25, DEFL[2] - 0.12), "dark")
    S((0.12, 0.3, 0.12), (GOV_PIT[0], PIT + 0.18, GOV_PIT[2]), "dark")
    # rope holes in the slab
    S((0.25, 0.31, 0.12), (CAR_HITCH[0], MR, -0.4), "dark"); S((0.25, 0.31, 0.12), (DEFL[0] - 0.15, MR, -0.65), "dark")


def build_car(vis, car, y0):
    b, n = car, "car"
    B = lambda size, pos, c, tag=None: vis.box(b, n, size, (pos[0], pos[1] + y0, pos[2]), c, tag)
    B((2.6, 0.12, 1.9), (0.4, 0.0, -0.1), "car"); B((2.6, 0.08, 1.9), (0.4, 2.36, -0.1), "car")
    B((0.06, 2.3, 1.9), (-0.87, 1.18, -0.1), "car"); B((0.06, 2.3, 1.9), (1.67, 1.18, -0.1), "car")
    B((2.6, 2.3, 0.06), (0.4, 1.18, -1.02), "car")
    B((0.45, 2.3, 0.06), (-0.62, 1.18, 0.82), "car"); B((1.3, 2.3, 0.06), (1.05, 1.18, 0.82), "car")
    B((2.9, 0.1, 0.12), (0.4, 2.62, -0.1), "dark", "crosshead")
    B((0.2, 0.12, 0.2), (CAR_HITCH[0], 2.62, CAR_HITCH[2]), "steel", "hitch")
    for i, (x, y) in enumerate([(-1.12, 2.5), (1.92, 2.5), (-1.12, -0.1), (1.92, -0.1)]):
        B((0.1, 0.14, 0.1), (x, y, -0.1), "dark", f"guide{i}")
    B((2.0, 0.22, 0.1), (0.6, 2.52, 0.78), "dark")                    # door header
    B((1.9, 0.03, 0.06), (0.6, 2.4, 0.83), "rail", "door_rail")
    # SIDOOR at data-sheet sizes: M3 L motor (236 mm, Ø63, gear 85 x 98 mm) and the AT40 relay (320 x 60 x 80 mm)
    vis.cyl(b, n, 0.0315, 0.151, (1.45 - 0.118, 2.70 + y0, 0.80), "x", "motor", "m3")
    B((0.085, 0.098, 0.085), (1.45, 2.70, 0.80), "dark")
    B((0.32, 0.06, 0.08), (0.75, 2.69, 0.70), "at40", "at40")
    B((1.7, 0.012, 0.03), (0.6, 2.57, 0.88), "belt", "belt"); B((1.7, 0.012, 0.03), (0.6, 2.47, 0.88), "belt")
    vis.cyl(b, n, 0.05, 0.05, (-0.25, 2.52 + y0, 0.86), "z", "steel")  # belt idler (static look)
    # kit on the car: car-top module (radio), car accelerometer, door current clamp
    B((0.32, 0.14, 0.22), (0.1, 2.75, 0.1), "kit", "kit_car")
    vis.cyl(b, n, 0.006, 0.16, (0.22, 2.9 + y0, 0.1), "y", "dark")
    B((0.06, 0.04, 0.06), (-0.4, 2.7, 0.1), "kit", "kit_acc_car")
    vis.cyl(b, n, 0.025, 0.04, (1.2, 2.70 + y0, 0.80), "x", "kit", "kit_clamp_door")
    B((0.3, 0.04, 0.04), (GOV_ARM[0] + 0.12, GOV_ARM[1], GOV_ARM[2]), "rail", "gov_arm")


def build_cw(vis, cw):
    p = cw.GetPos()
    vis.box(cw, "cw", (0.5, CW_H, 0.22), (p.x, p.y, p.z), "cw", "cw")
    vis.box(cw, "cw", (0.14, 0.08, 0.05), (p.x, p.y + CW_H / 2 + 0.04, p.z + 0.12), "kit", "kit_cw")
    vis.box(cw, "cw", (0.12, 0.12, 0.12), (p.x, p.y + CW_H / 2 + 0.06, p.z), "steel")


def build_door(vis, door, y0):
    vis.box(door, "door", (0.8, 2.2, 0.05), (0, 1.18 + y0, DOOR_Z), "door", "door")
    vis.box(door, "door", (0.8, 0.1, 0.04), (0, 2.33 + y0, DOOR_Z), "steel", "hanger")
    vis.box(door, "door", (0.05, 0.03, 0.05), (0.15, 2.36 + y0, 0.9), "kit", "kit_acc_door")


def build_rotor(vis, rotor):
    c = ROTOR
    vis.cyl(rotor, "rotor", 0.03, 0.9, (c[0] - 0.2, c[1], c[2]), "x", "steel")                  # shaft through the drum
    vis.cyl(rotor, "rotor", DRUM_R, 0.12, (DRUM_X, c[1], c[2]), "x", "steel", "drum")
    vis.spokes(rotor, "rotor", (DRUM_X, c[1], c[2]), DRUM_R, 0.12, "x", 2)
    vis.cyl(rotor, "rotor", 0.14, 0.03, (c[0] + 0.29, c[1], c[2]), "x", "dark", "fan")
    vis.spokes(rotor, "rotor", (c[0] + 0.29, c[1], c[2]), 0.14, 0.03, "x", 3)


def build_wheel(vis, body, name, centre, r, width, n_spokes, tag=None):
    vis.cyl(body, name, r, width, centre, "z", "steel", tag)
    vis.spokes(body, name, centre, r, width, "z", n_spokes)
