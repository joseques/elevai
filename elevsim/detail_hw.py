"""Small hardware detail: bolts, nuts, washers, rivets, gussets, rope terminations and rope clamps.

Hooked from geometry.build_static / build_car / build_cw. Every function adds Chrono visual shapes
(through the Visuals helper) on the body the part is fixed to; nothing here changes the physics.

What is drawn
- Rope terminations at the car and counterweight hitches, one per rope: wedge socket (body, wedge
  side plates, pin), the rope tail coming out of the socket and held to the live rope by 3 U-bolt
  clamps (saddle, U-bolt, 2 nuts), the shackle rod through the hitch plate and the crosshead, a
  compression spring (helix of wire) under it, washer and double nut.
- The governor rope clamp on the safety lever: two jaws, two bolts with nuts.
- Guide rails: every bracket gets its wall foot with two anchor bolts, the bolts that join the two
  halves of the bracket, two rail clips with their bolts; fishplates with 4 bolts at every 5 m
  rail joint (car and counterweight rails).
- Car sling and counterweight frame: gusset plates at the corners with rivet rows, bolts at the
  stile / crosshead / plank joints.
- Anchor nuts at the four corners of the controller cabinet plinth.
The machine (bedplate, gearbox, motor, brake, sheave) is not touched here.
"""
import math
import pychrono as chrono

SQ3 = math.sqrt(3.0)
ROPE_DX = (-0.045, -0.015, 0.015, 0.045)      # the 4 hoist ropes across x at each hitch
SOCKET_TOP = 0.32                             # rope enters the socket this far above the hitch point (ropes.py)
CW_SOCKET_TOP = 0.07


def _rot(axis, a):
    return {"x": chrono.QuatFromAngleX, "y": chrono.QuatFromAngleY, "z": chrono.QuatFromAngleZ}[axis](a)


class _Hw:
    """Hardware drawn on one body with global coordinates."""

    def __init__(self, vis, body, name):
        self.v, self.b, self.n = vis, body, name

    def box(self, size, pos, c, rot=None):
        self.v.box(self.b, self.n, size, pos, c, None, rot)

    def cyl(self, r, h, pos, axis, c):
        self.v.cyl(self.b, self.n, r, h, pos, axis, c)

    def seg(self, a, b, r, c):
        self.v.seg(self.b, self.n, a, b, r, c)

    def sph(self, r, pos, c):
        self.v.sphere(self.b, self.n, r, pos, c)

    def hexnut(self, pos, axis, f, h, c="steel"):
        """Hexagon prism (nut or bolt head), across-flats f, height h along axis."""
        w = f / SQ3
        size = {"x": (h, f, w), "y": (f, h, w), "z": (f, w, h)}[axis]
        for k in range(3):
            self.box(size, pos, c, _rot(axis, k * math.pi / 3))

    def bolt(self, pos, axis, sign, f=0.019, c="steel", stud=0.012, washer=True):
        """Bolt head (or nut) seated on a face at pos, sticking out towards sign along axis."""
        i = "xyz".index(axis)
        def at(d):
            p = list(pos); p[i] += sign * d; return tuple(p)
        if washer:
            self.cyl(f * 0.85, 0.0025, at(0.00125), axis, c)
        self.hexnut(at(0.0025 + f * 0.33), axis, f, f * 0.66, c)
        if stud:
            self.cyl(f * 0.27, stud, at(0.0025 + f * 0.66 + stud / 2), axis, c)

    def spring(self, x, z, y0, y1, r, wire, turns, c="ochre"):
        n = int(turns * 8)
        pts = [(x + r * math.cos(2 * math.pi * k / 8), y0 + (y1 - y0) * k / n, z + r * math.sin(2 * math.pi * k / 8))
               for k in range(n + 1)]
        for a, b in zip(pts, pts[1:]):
            self.seg(a, b, wire, c)

    def gusset(self, corner, dx, dy, z, zs, size, t, c="paint"):
        """Triangular corner plate on a member face (plate centre plane z, outward side zs): a square
        turned 45 deg centred on the inside corner, so the part outside the members reads as a
        triangle. (dx, dy) point from the corner into the open side of the joint. Three rivets."""
        cx, cy = corner
        self.box((size, size, t), (cx, cy, z), c, _rot("z", math.pi / 4))
        s = size * 0.707
        zr = z + zs * (t / 2 + 0.002)
        for a, b in ((0.5, 0.14), (0.14, 0.5), (0.27, 0.27)):
            self.sph(0.0065, (cx + dx * a * s, cy + dy * b * s, zr), c)

    def rivet_row(self, a, b, n, r=0.0065, c="paint"):
        for k in range(n):
            t = (k + 0.5) / n
            self.sph(r, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t), c)

    def termination(self, x, z, y_top, y_plate_top, y_plate_bot, y_under, up_clear, spring_len=0.1):
        """Rope end: wedge socket under the rope at y_top, rod down through the hitch plate and the beam
        under it, spring under the beam (bottom face y_under), washer and double nut.
        up_clear: room above the socket for the rope tail and its 3 clamps."""
        so_h = 0.13
        y_sb = y_top - so_h                                # socket bottom
        # socket body: narrow at the bottom (pin eye), wide where the wedge sits
        self.box((0.022, 0.045, 0.026), (x, y_sb + 0.0225, z), "dark")
        self.box((0.026, 0.085, 0.044), (x, y_top - 0.0425, z), "dark")
        self.box((0.004, 0.07, 0.03), (x - 0.0145, y_top - 0.045, z), "steel")      # wedge side plates
        self.box((0.004, 0.07, 0.03), (x + 0.0145, y_top - 0.045, z), "steel")
        self.cyl(0.006, 0.032, (x, y_sb + 0.012, z), "x", "steel")                 # clevis pin
        # rope tail out of the socket, alongside the live rope, with 3 U-bolt clamps
        zt = z + 0.013
        tail_top = y_top + up_clear
        self.seg((x, y_top, zt - 0.004), (x, tail_top, zt), 0.0048, "rail")
        self.sph(0.0048, (x, tail_top, zt), "c_blue")                              # taped tail end
        for k in range(3):
            yc = y_top + up_clear * (0.25 + 0.3 * k)
            self.box((0.022, 0.018, 0.008), (x, yc, z - 0.009), "steel")             # saddle on the live rope
            for sx in (-1, 1):                                                      # U-bolt legs and nuts
                self.seg((x + sx * 0.0085, yc, z - 0.013), (x + sx * 0.0085, yc, zt + 0.006), 0.0018, "steel")
                self.hexnut((x + sx * 0.0085, yc, z - 0.016), "z", 0.008, 0.005)
            self.seg((x - 0.0085, yc, zt + 0.006), (x + 0.0085, yc, zt + 0.006), 0.0018, "steel")   # U bend over the tail
        # spring, washers and double nut under the beam
        y_sp0, y_sp1 = y_under - 0.005 - spring_len, y_under - 0.005
        # shackle rod from the socket down through plate and beam
        self.seg((x, y_sb, z), (x, y_sp0 - 0.055, z), 0.0055, "steel")
        self.cyl(0.014, 0.006, (x, y_plate_top + 0.003, z), "y", "steel")          # washer on the plate
        self.cyl(0.014, 0.004, (x, y_under - 0.002, z), "y", "steel")
        self.spring(x, z, y_sp0, y_sp1, 0.0105, 0.0022, 5.5 * spring_len / 0.1)
        self.cyl(0.014, 0.004, (x, y_sp0 - 0.002, z), "y", "steel")
        self.hexnut((x, y_sp0 - 0.012, z), "y", 0.02, 0.014)
        self.hexnut((x, y_sp0 - 0.029, z), "y", 0.02, 0.012)
        self.cyl(0.0055, 0.02, (x, y_sp0 - 0.045, z), "y", "steel")                # thread end
        self.cyl(0.0015, 0.022, (x, y_sp0 - 0.05, z), "z", "steel")                 # split pin


# ---------------- static: rails, brackets, fishplates, cabinet plinth ----------------
def build_static(vis, ground):
    from . import geometry as G
    from . import wiring as W
    h = _Hw(vis, ground, "ground")
    rail_y0 = G.PIT + 0.05
    rail_y1 = G.MR - 0.3
    joints = [rail_y0 + 5.0 * k for k in range(1, 6) if rail_y0 + 5.0 * k < rail_y1 - 0.5]
    # car rails: flange (0.012 thick in x, 0.09 wide in z) on the wall side, blade towards the car
    for rx, sgn in ((G.CAR_RAIL_X[0], 1), (G.CAR_RAIL_X[1], -1)):
        wall = G.HX0 if sgn > 0 else G.HX1
        zf = G.CAR_Z
        fl_back = rx - sgn * 0.012                                          # wall-side face of the flange
        for f in range(G.FLOORS + 1):
            yb = f * G.FH + 1.4
            # wall foot of the bracket with two anchor bolts
            h.box((0.012, 0.16, 0.16), (wall + sgn * 0.006, yb - 0.02, zf - 0.04), "paint")
            for dy in (-0.075, 0.035):
                h.bolt((wall + sgn * 0.012, yb + dy, zf - 0.09), "x", sgn, f=0.022, stud=0.015)
                h.bolt((wall + sgn * 0.012, yb + dy, zf + 0.01), "x", sgn, f=0.022, stud=0.015)
            # the two bracket halves overlap near the middle, joined by two bolts
            xm = (rx + wall) / 2
            for dx in (-0.03, 0.03):
                h.bolt((xm + dx, yb + 0.02, zf - 0.066), "z", -1, f=0.017)
                h.hexnut((xm + dx, yb + 0.02, zf - 0.049), "z", 0.017, 0.011)
            # rail clips on both edges of the flange, bolted through the bracket plate
            for sz in (-1, 1):
                zc = zf + sz * 0.052
                h.box((0.008, 0.05, 0.03), (rx + sgn * 0.004, yb, zc), "dark")
                h.bolt((rx + sgn * 0.008, yb, zc + sz * 0.004), "x", sgn, f=0.017, stud=0.01)
                h.hexnut((fl_back - sgn * 0.024, yb, zc + sz * 0.004), "x", 0.017, 0.011)
        for yj in joints:
            h.box((0.012, 0.3, 0.09), (fl_back - sgn * 0.006, yj, zf), "rail")      # fishplate behind the flange
            for dy in (-0.1, -0.035, 0.035, 0.1):
                for sz in (-1, 1):
                    h.hexnut((rx + sgn * 0.0055, yj + dy, zf + sz * 0.03), "x", 0.016, 0.011)
                    h.hexnut((fl_back - sgn * 0.017, yj + dy, zf + sz * 0.03), "x", 0.016, 0.011)
    # counterweight rails: flange in the x-y plane (0.08 wide), blade towards +z
    for rx in G.CW_RAIL_X:
        zf = G.CW_Z - 0.035                                                 # flange centre
        for f in range(G.FLOORS + 1):
            yb = f * G.FH + 1.4
            h.box((0.12, 0.14, 0.012), (rx, yb, G.HZ0 + 0.006), "paint")               # wall foot
            for sx in (-1, 1):
                h.bolt((rx + sx * 0.042, yb + 0.04, G.HZ0 + 0.012), "z", 1, f=0.02, stud=0.012)
                h.bolt((rx + sx * 0.042, yb - 0.04, G.HZ0 + 0.012), "z", 1, f=0.02, stud=0.012)
                h.box((0.022, 0.045, 0.007), (rx + sx * 0.046, yb, zf + 0.0085), "dark")  # rail clip
                h.bolt((rx + sx * 0.05, yb, zf + 0.012), "z", 1, f=0.015, stud=0.008)
        for yj in joints:
            h.box((0.08, 0.3, 0.01), (rx, yj, zf - 0.01), "rail")
            for dy in (-0.1, -0.035, 0.035, 0.1):
                for sx in (-1, 1):
                    h.hexnut((rx + sx * 0.026, yj + dy, zf + 0.0095), "z", 0.015, 0.009)
                    h.hexnut((rx + sx * 0.026, yj + dy, zf - 0.02), "z", 0.015, 0.009)
    # controller cabinet plinth: anchor nuts and washers at the corners
    c = W.CAB
    for x in (c["x0"] + 0.04, c["x1"] - 0.04):
        for z in (c["z0"] + 0.04, c["z1"] - 0.04):
            h.bolt((x, G.MR + 0.1, z), "y", 1, f=0.02, stud=0.014)


# ---------------- car: rope terminations, sling joints, governor rope clamp ----------------
def build_car(vis, car, y0):
    from . import geometry as G
    h = _Hw(vis, car, "car")
    Y = lambda y: y + y0
    hy = G.CAR_HITCH[1]
    for dx in ROPE_DX:
        h.termination(G.CAR_X + dx, G.CAR_Z, Y(hy + SOCKET_TOP), Y(3.115), Y(3.085), Y(2.88), up_clear=0.26)
    # sling: stiles (0.08 x 3.25 x 0.16) meet the crosshead (y 2.88..3.08) and the plank (y -0.36..-0.16)
    x0, x1 = G.CAR_X - G.CAR_W / 2, G.CAR_X + G.CAR_W / 2
    for sx, s in ((x0 - 0.1, 1), (x1 + 0.1, -1)):
        for zs in (-1, 1):
            zf = G.CAR_Z + zs * 0.084
            # gussets inside the corners (towards the car centre); the plank is 0.18 deep
            h.gusset((sx + s * 0.04, Y(2.88)), s, -1, zf, zs, 0.2, 0.008)
            h.gusset((sx + s * 0.04, Y(-0.16)), s, 1, G.CAR_Z + zs * 0.094, zs, 0.2, 0.008)
            # bolts through stile and crosshead / plank
            for by in (2.93, 3.03, -0.21, -0.31):
                zb = G.CAR_Z + zs * (0.098 if by < 0 else 0.088)
                for bx in (-0.02, 0.02):
                    h.bolt((sx + bx, Y(by), zb), "z", zs, f=0.018, stud=0.0, washer=True)
            # rivet rows along the stile
            h.rivet_row((sx - 0.025, Y(0.1), zf + zs * 0.004), (sx - 0.025, Y(2.7), zf + zs * 0.004), 14)
            h.rivet_row((sx + 0.025, Y(0.1), zf + zs * 0.004), (sx + 0.025, Y(2.7), zf + zs * 0.004), 14)
    # rivets along crosshead and plank faces
    for zs in (-1, 1):
        for yy in (2.91, 3.05, -0.19, -0.33):
            zr = G.CAR_Z + zs * (0.092 if yy < 0 else 0.082)
            h.rivet_row((x0 + 0.05, Y(yy), zr), (x1 - 0.05, Y(yy), zr), 16)
    # governor rope clamp on the safety lever: jaws either side of the rope, two bolts
    gx, gy, gz = G.GOV_ARM
    for sz in (-1, 1):
        h.box((0.05, 0.07, 0.01), (gx, Y(gy), gz + sz * 0.009), "steel")
    for dy in (-0.022, 0.022):
        h.seg((gx + 0.018, Y(gy + dy), gz - 0.025), (gx + 0.018, Y(gy + dy), gz + 0.025), 0.004, "steel")
        h.hexnut((gx + 0.018, Y(gy + dy), gz - 0.018), "z", 0.013, 0.008)
        h.hexnut((gx + 0.018, Y(gy + dy), gz + 0.018), "z", 0.013, 0.008)
    h.box((0.03, 0.03, 0.03), (gx + 0.03, Y(gy - 0.045), gz), "red")          # tripping lever link


# ---------------- counterweight: rope terminations, frame joints ----------------
def build_cw(vis, cw):
    from . import geometry as G
    p = cw.GetPos()
    X, Y0, Z = p.x, p.y, p.z
    h = _Hw(vis, cw, "cw")
    hh = G.CW_H
    hy = G.CW_HITCH[1]
    # plate top hh/2+0.175, top beam y hh/2+0.03 .. hh/2+0.15
    for dx in ROPE_DX:
        h.termination(X + dx, Z, Y0 + hy + CW_SOCKET_TOP, Y0 + hh / 2 + 0.175, Y0 + hh / 2 + 0.145, Y0 + hh / 2 + 0.03,
                      up_clear=0.26, spring_len=0.065)
    for sx, s in ((-0.47, 1), (0.47, -1)):
        for zs in (-1, 1):
            zf = zs * 0.074
            h.gusset((X + sx + s * 0.03, Y0 + hh / 2 + 0.03), s, -1, Z + zf, zs, 0.16, 0.008)
            h.gusset((X + sx + s * 0.03, Y0 - hh / 2 - 0.03), s, 1, Z + zf, zs, 0.16, 0.008)
            for by in (hh / 2 + 0.06, hh / 2 + 0.12, -hh / 2 - 0.06, -hh / 2 - 0.12):
                h.bolt((X + sx, Y0 + by, Z + zf + zs * 0.004), "z", zs, f=0.018, stud=0.0)
            h.rivet_row((X + sx, Y0 - hh / 2 + 0.1, Z + zf + zs * 0.004), (X + sx, Y0 + hh / 2 - 0.1, Z + zf + zs * 0.004), 10)
