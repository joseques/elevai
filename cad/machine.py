"""CAD models of the traction machine and the machine-room slab, built with CadQuery and exported
as Wavefront meshes for the Chrono visual shapes (and the web viewer).

Each part is modelled in the same global coordinates as elevsim/geometry.py (y up, metres) and
written relative to the Chrono body it belongs to: ground parts as they are, the sheave relative
to SHEAVE, the rotor (worm shaft, brake drum, coupling, handwheel) relative to ROTOR. One OBJ per
body and colour, listed in assets/meshes/machine.json with a tag anchor where the viewer puts labels.

cad/geo.json holds the layout constants (the CAD environment has no pychrono); refresh it with
    python cad/dump_geo.py            (chrono environment)
then build the meshes with the "cad" environment (CadQuery 2.x):
    python cad/machine.py
"""
import json, math, os, sys
import cadquery as cq
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "meshes")
G = json.load(open(os.path.join(HERE, "geo.json")))
V = cq.Vector
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
AX = {"x": X, "y": Y, "z": Z, "-x": -X, "-y": -Y, "-z": -Z}

MR, SHEAVE, R = G["MR"], G["SHEAVE"], G["SHEAVE_R"]
ROTOR, GEARBOX = G["ROTOR"], G["GEARBOX"]
DRUM_Z, DRUM_R, MOTOR_Z = G["DRUM_Z"], G["DRUM_R"], G["MOTOR_Z"]
BASE = MR + 0.28                          # top of the bedplate
ZA, ZB = SHEAVE[2] - 0.35, MOTOR_Z + 0.2  # sleeper lines


# ---------------------------------------------------------------- primitives
def box(c, s):
    return cq.Solid.makeBox(s[0], s[1], s[2], V(c[0] - s[0] / 2, c[1] - s[1] / 2, c[2] - s[2] / 2))



def fbox(solid, axis, r):
    """Box with its edges parallel to axis rounded; radius clamped, falls back to sharp edges."""
    bb = solid.BoundingBox()
    dims = {"X": (bb.ylen, bb.zlen), "Y": (bb.xlen, bb.zlen), "Z": (bb.xlen, bb.ylen)}[axis]
    r = min(r, 0.45 * min(dims))
    try:
        return cq.Workplane().add(solid).edges("|" + axis).fillet(r).val()
    except Exception:
        return solid


def cyl(r, h, c, axis):
    """Cylinder of radius r and length h centred at c along axis 'x'|'y'|'z'."""
    d = AX[axis]
    return cq.Solid.makeCylinder(r, h, V(*c) - d * (h / 2), d)


def tube(r_out, r_in, h, c, axis):
    return cyl(r_out, h, c, axis).cut(cyl(r_in, h * 1.01, c, axis))


def hexprism(af, h, p, d):
    """Hex with across-flats af, height h, base at p, along unit direction d."""
    w = cq.Workplane("XY").polygon(6, af / math.cos(math.pi / 6)).extrude(h).val()
    return _orient(w, d).translate(V(*p))


def _orient(shape, d):
    d = V(*d) if not isinstance(d, cq.Vector) else d
    d = d.normalized()
    zv = V(0, 0, 1)
    ax = zv.cross(d)
    if ax.Length < 1e-9:
        return shape if d.z > 0 else shape.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    ang = math.degrees(math.acos(max(-1, min(1, zv.dot(d)))))
    return shape.rotate(V(0, 0, 0), ax, ang)


def bolt(p, d, size=0.016, length=0.03):
    """Hex bolt head + washer sitting on a surface at p, head pointing along d; short shank into the part."""
    d = V(*d).normalized()
    p = V(*p)
    washer = cq.Solid.makeCylinder(size * 1.05, size * 0.18, p, d)
    head = hexprism(size * 1.5, size * 0.65, (p + d * (size * 0.18)).toTuple(), d)
    shank = cq.Solid.makeCylinder(size / 2, length, p - d * length, d)
    return [washer, head, shank]


def nut_on_stud(p, d, size=0.016, stick=0.012):
    """Washer, hex nut and the stud end sticking out of it, on a surface at p facing d."""
    d = V(*d).normalized()
    p = V(*p)
    washer = cq.Solid.makeCylinder(size * 1.05, size * 0.18, p, d)
    nut = hexprism(size * 1.6, size * 0.8, (p + d * (size * 0.18)).toTuple(), d)
    stud = cq.Solid.makeCylinder(size / 2, size * 0.98 + stick, p, d)
    return [washer, nut, stud]


def bolt_circle(centre, axis, r_circle, n, size, face_offset, phase=0.0):
    """n bolts on a circle around an axis ('x','y','z'), heads facing out along +/- axis by face_offset sign."""
    d = AX[axis] * (1 if face_offset >= 0 else -1)
    out = []
    u = {"x": (Y, Z), "y": (Z, X), "z": (X, Y)}[axis]
    for k in range(n):
        a = phase + 2 * math.pi * k / n
        p = V(*centre) + AX[axis] * face_offset + u[0] * (r_circle * math.cos(a)) + u[1] * (r_circle * math.sin(a))
        out += bolt(p.toTuple(), d.toTuple(), size)
    return out


def helix_spring(r_coil, r_wire, pitch, length, p, d):
    path = cq.Wire.makeHelix(pitch, length, r_coil)
    prof = cq.Workplane("XZ").center(r_coil, 0).circle(r_wire)
    s = prof.sweep(cq.Workplane().add(path), isFrenet=True).val()
    return _orient(s, d).translate(V(*p))


def channel(p0, p1, h, b, tw, tf, web_dir):
    """UPN channel from p0 to p1 (along one axis), web facing web_dir (unit vector perpendicular to the run)."""
    p0, p1, w = V(*p0), V(*p1), V(*web_dir).normalized()
    run = (p1 - p0)
    L = run.Length
    r = run.normalized()
    up = Y if abs(r.dot(Y)) < 0.9 else X
    # profile in the plane perpendicular to run: height along 'up', flanges pointing away from web_dir
    side = -w
    pts = []
    web = cq.Solid.makeBox(1, 1, 1)  # placeholder replaced below
    parts = []
    # web plate
    parts.append(_slab(p0 + w * (tw / 2), r, up, w, L, h, tw))
    for s in (-1, 1):
        c = p0 + up * (s * (h / 2 - tf / 2)) + side * (b / 2 - tw) + w * (tw / 2) * 0
        parts.append(_slab(p0 + up * (s * (h / 2 - tf / 2)) + w * (tw) + side * (b / 2) + w * (-tw / 2) * 0 - w * 0, r, up, w, L, tf, b))
    return parts


def _slab(c0, r, up, w, L, h_up, t_w):
    """Rectangular bar starting at centre-line point c0, running L along r, h_up along up, t_w along w."""
    # build axis-aligned then place: assume r, up, w are axis-aligned unit vectors
    sx = abs(r.x) * L + abs(up.x) * h_up + abs(w.x) * t_w
    sy = abs(r.y) * L + abs(up.y) * h_up + abs(w.y) * t_w
    sz = abs(r.z) * L + abs(up.z) * h_up + abs(w.z) * t_w
    c = c0 + r * (L / 2)
    return box(c.toTuple(), (sx, sy, sz))


# ---------------------------------------------------------------- export
class Model:
    def __init__(self):
        self.groups = {}       # (body, colour) -> list of solids
        self.tags = {}         # tag -> (body, anchor)

    def add(self, body, colour, *solids):
        for s in solids:
            if isinstance(s, (list, tuple)):
                self.add(body, colour, *s)
            elif isinstance(s, cq.Workplane):
                self.groups.setdefault((body, colour), []).extend(s.vals())
            else:
                self.groups.setdefault((body, colour), []).append(s)

    def tag(self, name, body, anchor):
        self.tags[name] = (body, anchor)

    def export(self, origins, prefix, tol=0.0015, ang=0.25):
        os.makedirs(OUT, exist_ok=True)
        index = []
        for (body, colour), solids in sorted(self.groups.items()):
            o = np.array(origins[body])
            verts, faces, n = [], [], 0
            for s in solids:
                diag = s.BoundingBox().DiagonalLength
                a = 0.55 if diag < 0.08 else (0.4 if diag < 0.3 else ang)   # small hardware gets fewer facets
                for f in s.Faces():
                    vs, ts = f.tessellate(tol, a)
                    if not ts:
                        continue
                    verts.extend([(v.x, v.y, v.z) for v in vs])
                    faces.extend([(a_ + n, b + n, c + n) for a_, b, c in ts])
                    n += len(vs)
            m = trimesh.Trimesh(np.array(verts) - o, np.array(faces), process=False)
            fn = f"{prefix}_{body}_{colour}.obj"
            vn = m.vertex_normals   # faces are not shared between BRep faces, so edges stay sharp
            with open(os.path.join(OUT, fn), "w") as fh:
                fh.write("".join("v %.4f %.4f %.4f\n" % tuple(v) for v in m.vertices))
                fh.write("".join("vn %.3f %.3f %.3f\n" % tuple(v) for v in vn))
                fh.write("".join("f %d//%d %d//%d %d//%d\n" % (a_ + 1, a_ + 1, b + 1, b + 1, c + 1, c + 1) for a_, b, c in m.faces))
            index.append(dict(body=body, c=colour, f=f"meshes/{fn}", tris=len(faces)))
            print(f"{fn:42s} {len(faces):7d} tris")
        tags = {k: dict(body=b, p=[round(v - origins[b][i], 4) for i, v in enumerate(a)]) for k, (b, a) in self.tags.items()}
        return index, tags


# ---------------------------------------------------------------- parts
def bedplate(M):
    """Welded bedplate of UPN 80 channels on rubber pads and anchor bolts into the concrete sleepers."""
    x0, x1 = SHEAVE[0] - 0.32, GEARBOX[0] + 0.4
    z0, z1 = ZA - 0.1, ZB + 0.1
    y0, h = BASE - 0.08, 0.08
    yc = y0 + h / 2
    steel = []
    for xs, wdir in ((x0, 1), (x1, -1)):          # longitudinal channels along z, webs outward
        xw = xs - wdir * 0.003
        steel.append(box((xs + wdir * 0.003, yc, (z0 + z1) / 2), (0.006, h, z1 - z0)))
        for s in (-1, 1):
            steel.append(box((xs + wdir * 0.0225, yc + s * (h / 2 - 0.004), (z0 + z1) / 2), (0.045, 0.008, z1 - z0)))
    for zc in (z0 + 0.03, (z0 + z1) / 2 - 0.15, z1 - 0.03):   # cross members along x, welded between
        steel.append(box(((x0 + x1) / 2, yc, zc), (x1 - x0 - 0.012, h - 0.016, 0.006)))
        for s in (-1, 1):
            steel.append(box(((x0 + x1) / 2, yc + s * (h / 2 - 0.004), zc + 0.02), (x1 - x0 - 0.012, 0.008, 0.045)))
    # top plates under the gearbox and the motor (bolted parts sit on them)
    steel.append(box((GEARBOX[0] + 0.02, BASE - 0.006, SHEAVE[2]), (0.56, 0.012, 0.7)))
    steel.append(box((ROTOR[0], BASE - 0.006, MOTOR_Z), (0.46, 0.012, 0.5)))
    steel.append(box((SHEAVE[0] - 0.22, BASE - 0.006, SHEAVE[2]), (0.2, 0.012, 0.36)))
    # weld beads along the channel / cross-member joints (small fillets as thin bars)
    for xs, wdir in ((x0, 1), (x1, -1)):
        for zc in (z0 + 0.03, (z0 + z1) / 2 - 0.15, z1 - 0.03):
            steel.append(box((xs + wdir * 0.009, BASE - 0.008, zc + 0.012), (0.006, 0.006, 0.03)))
    M.add("ground", "paint", steel)
    # sleepers: concrete blocks with a steel channel cap, rubber pads, anchor bolts
    for zs in (ZA, ZB):
        M.add("ground", "concrete", box(((G["HX0"] + G["HX1"]) / 2, MR + 0.055, zs), (G["HX1"] - G["HX0"] + 0.4, 0.11, 0.26)))
        M.add("ground", "rail", box(((G["HX0"] + G["HX1"]) / 2, MR + 0.135, zs), (G["HX1"] - G["HX0"] + 0.3, 0.05, 0.12)))
        for xs in (x0 + 0.02, x1 - 0.02):
            M.add("ground", "rubber", box((xs, MR + 0.18, zs), (0.11, 0.04, 0.11)))
            for dz in (-0.04, 0.04):
                M.add("ground", "steel", nut_on_stud((xs, BASE - 0.008 + 0.008, zs + dz), Y, 0.016, 0.015))
    # bolts holding the gearbox, pedestal and motor feet to the top plates
    for (cx, cz, dx, dz) in ((GEARBOX[0] + 0.02, SHEAVE[2], 0.24, 0.31), (ROTOR[0], MOTOR_Z, 0.19, 0.2), (SHEAVE[0] - 0.22, SHEAVE[2], 0.07, 0.14)):
        for sx in (-1, 1):
            for sz in (-1, 1):
                M.add("ground", "steel", bolt((cx + sx * dx, BASE + 0.02, cz + sz * dz), Y, 0.018))


def gearbox(M):
    """Cast worm gearbox: lower case, wheel case with ribs, split flange with bolts, bearing caps, worm barrel,
    lifting eye, oil sight and breather."""
    gx, gy, gz = GEARBOX
    sy, sz = SHEAVE[1], SHEAVE[2]
    ytop = sy - 0.1
    lower = fbox(box((gx, (BASE + 0.02 + ytop) / 2, sz), (0.46, ytop - BASE - 0.02, 0.62)), "Y", 0.04)
    foot = fbox(box((gx + 0.02, BASE + 0.012, sz), (0.56, 0.024, 0.7)), "Y", 0.03)
    wheel = cyl(0.36, 0.44, (gx, sy, sz), "x")
    case = cq.Workplane().add(lower.fuse(foot).fuse(wheel)).val()
    # radial ribs on both faces of the wheel case
    for sx in (-1, 1):
        for k in range(6):
            a = math.pi * (0.15 + 0.7 * k / 5)
            c = (gx + sx * 0.225, sy + 0.25 * math.sin(a), sz + 0.25 * math.cos(a))
            rib = box(c, (0.02, 0.2, 0.03))
            rib = rib.rotate(V(*c), V(*c) + X, math.degrees(a) - 90)
            case = case.fuse(rib)
    # split flange at the shaft height with its bolts
    flange = box((gx, sy, sz), (0.48, 0.022, 0.78)).cut(cyl(0.2, 0.6, (gx, sy, sz), "x"))
    M.add("ground", "green", case, flange)
    for zz in (-0.36, -0.22, 0.22, 0.36):
        for xx in (-0.17, 0.0, 0.17):
            M.add("ground", "steel", bolt((gx + xx, sy + 0.011, sz + zz), Y, 0.014))
    # bearing caps on the wheel shaft (both sides) with bolt circles
    for sx in (-1, 1):
        cap = cyl(0.13, 0.03, (gx + sx * 0.235, sy, sz), "x")
        M.add("ground", "green", cap)
        M.add("ground", "steel", bolt_circle((gx, sy, sz), "x", 0.105, 8, 0.012, sx * 0.25))
    # worm barrel along z with end caps and their bolts
    yb = ROTOR[1]
    zf, zr = sz - 0.31, DRUM_Z - 0.1
    barrel = cyl(0.11, zr - zf, (gx, yb, (zf + zr) / 2), "z")
    M.add("ground", "green", barrel)
    for zc, sgn in ((zf - 0.015, -1), (zr + 0.015, 1)):
        M.add("ground", "green", tube(0.125, 0.035, 0.03, (gx, yb, zc), "z"))
        M.add("ground", "steel", bolt_circle((gx, yb, zc), "z", 0.1, 6, 0.011, sgn * 0.015, phase=0.3))
    # lifting eye, oil sight glass, breather plug, drain plug
    eye = cyl(0.05, 0.025, (gx, sy + 0.4, sz), "x").cut(cyl(0.025, 0.03, (gx, sy + 0.4, sz), "x"))
    M.add("ground", "green", eye, box((gx, sy + 0.355, sz), (0.025, 0.04, 0.06)))
    M.add("ground", "light", cyl(0.025, 0.012, (gx + 0.236, yb + 0.05, sz), "x"))
    M.add("ground", "steel", cyl(0.028, 0.008, (gx + 0.236, yb + 0.05, sz), "x").cut(cyl(0.022, 0.01, (gx + 0.236, yb + 0.05, sz), "x")))
    M.add("ground", "dark", hexprism(0.03, 0.03, (gx + 0.1, sy + 0.355, sz - 0.12), Y), cyl(0.012, 0.03, (gx - 0.23, BASE + 0.06, sz + 0.2), "x"))
    M.tag("gearbox", "ground", (gx, (BASE + ytop) / 2, sz))
    # outboard pedestal bearing (plummer block) for the sheave shaft
    px = SHEAVE[0] - 0.22
    ped = fbox(box((px, (BASE + 0.012 + sy - 0.07) / 2, sz), (0.1, sy - 0.07 - BASE - 0.012, 0.16)), "X", 0.02)
    pb = box((px, BASE + 0.03, sz), (0.12, 0.036, 0.3))
    housing = cyl(0.085, 0.11, (px, sy, sz), "x")
    capb = box((px, sy + 0.03, sz), (0.11, 0.03, 0.24))
    M.add("ground", "green", ped.fuse(pb).fuse(housing), capb)
    for dz in (-0.1, 0.1):
        M.add("ground", "steel", bolt((px, sy + 0.045, sz + dz), Y, 0.014))
        M.add("ground", "steel", bolt((px, BASE + 0.048, sz + dz * 1.25), Y, 0.016))
    M.add("ground", "dark", cyl(0.01, 0.02, (px, sy + 0.095, sz), "y"))   # grease nipple


def motor(M):
    """Foot-mounted motor: ribbed frame, end shields with bolt rings, feet with bolts, lifting eye, encoder."""
    x, y = ROTOR[0], ROTOR[1]
    L, r = 0.52, 0.2
    z0, z1 = MOTOR_Z - L / 2, MOTOR_Z + L / 2
    frame = cyl(r, L - 0.08, (x, y, MOTOR_Z), "z")
    for k in range(20):
        a = 2 * math.pi * k / 20
        if math.sin(a) < -0.55:
            continue                          # no ribs where the feet are
        c = (x + (r + 0.012) * math.cos(a), y + (r + 0.012) * math.sin(a), MOTOR_Z)
        fin = box(c, (0.006, 0.03, L - 0.12)).rotate(V(*c), V(*c) + Z, math.degrees(a) - 90)
        frame = frame.fuse(fin)
    shields = []
    for zc, sgn in ((z0 + 0.02, -1), (z1 - 0.02, 1)):
        shields.append(cyl(r + 0.005, 0.04, (x, y, zc), "z"))
        shields.append(cyl(0.09, 0.03, (x, y, zc + sgn * 0.035), "z"))
        M.add("ground", "steel", bolt_circle((x, y, zc), "z", r - 0.02, 6, 0.01, sgn * 0.02, phase=0.25))
    feet = []
    for sx in (-1, 1):
        feet.append(box((x + sx * 0.14, BASE + 0.08, MOTOR_Z), (0.06, 0.14, 0.4)))
        feet.append(box((x + sx * 0.17, BASE + 0.012, MOTOR_Z), (0.12, 0.024, 0.42)))
    eye = cyl(0.035, 0.02, (x, y + r + 0.05, MOTOR_Z), "x").cut(cyl(0.018, 0.03, (x, y + r + 0.05, MOTOR_Z), "x"))
    M.add("ground", "motor", frame, *shields, *feet, eye, box((x, y + r + 0.015, MOTOR_Z), (0.02, 0.04, 0.05)))
    # nameplate
    M.add("ground", "white", box((x - r - 0.016, y + 0.02, MOTOR_Z), (0.003, 0.07, 0.11)))
    # encoder on the non-drive end
    M.add("ground", "dark", cyl(0.075, 0.05, (x, y, z1 + 0.055), "z"))
    M.add("ground", "steel", bolt_circle((x, y, z1 + 0.055), "z", 0.06, 4, 0.006, 0.025))
    M.tag("motor", "ground", (x, y, MOTOR_Z))


def brake(M):
    """Double-shoe drum brake: base bracket, two arms on pivot pins, spring rod with springs and nuts,
    magnet with its plunger and manual release lever."""
    x, y = ROTOR[0], ROTOR[1]
    zc = DRUM_Z
    yb = y - 0.3
    base = fbox(box((x, (BASE + 0.012 + yb) / 2, zc), (0.46, yb - BASE - 0.012, 0.14)), "Z", 0.02)
    M.add("ground", "paint", base)
    for sx in (-1, 1):
        M.add("ground", "steel", bolt((x + sx * 0.19, BASE + 0.012, zc), Y, 0.016))
    for sx in (-1, 1):
        ax = x + sx * (DRUM_R + 0.075)
        piv = (ax, y - 0.28, zc)
        # arm: two side plates with a spacer, bent at the top towards the spring rod
        for dz in (-0.028, 0.028):
            plate = box((ax, y - 0.04, zc + dz), (0.05, 0.52, 0.01))
            plate = plate.cut(cyl(0.014, 0.03, (ax, y - 0.28, zc + dz), "z")).cut(cyl(0.01, 0.03, (ax, y + 0.2, zc + dz), "z"))
            M.add("ground", "paint", plate)
        M.add("ground", "paint", box((ax, y + 0.05, zc), (0.03, 0.06, 0.046)))
        # pivot pin with head and split pin
        M.add("ground", "steel", cyl(0.012, 0.1, piv, "z"), cyl(0.02, 0.008, (ax, y - 0.28, zc + 0.05), "z"))
        M.add("ground", "dark", box((ax, y - 0.28, zc - 0.05), (0.03, 0.003, 0.006)))
        # shoe pivot (shoe bodies are their own Chrono bodies)
        M.add("ground", "steel", cyl(0.01, 0.075, (ax - sx * 0.02, y, zc), "z"))
        # spring: helix between the arm and the nuts at the rod end
        M.add("ground", "red", helix_spring(0.026, 0.005, 0.016, 0.08, (ax + sx * 0.012, y + 0.2, zc), (sx, 0, 0)))
        M.add("ground", "steel", nut_on_stud((ax + sx * 0.094, y + 0.2, zc), (sx, 0, 0), 0.018, 0.02))
        M.add("ground", "steel", hexprism(0.03, 0.016, (ax + sx * 0.128, y + 0.2, zc), (sx, 0, 0)))
    M.add("ground", "steel", cyl(0.009, 0.62, (x, y + 0.2, zc), "x"))
    # magnet: finned body on a bracket, plunger, release lever
    my = y + 0.3
    mag = fbox(box((x, my, zc), (0.2, 0.14, 0.14)), "Y", 0.015)
    for k in range(5):
        mag = mag.fuse(box((x - 0.08 + k * 0.04, my + 0.075, zc), (0.012, 0.012, 0.14)))
    M.add("ground", "dark", mag, box((x, my - 0.085, zc), (0.12, 0.03, 0.1)))
    M.add("ground", "steel", cyl(0.012, 0.09, (x, my - 0.12, zc), "y"))
    M.add("ground", "steel", bolt_circle((x, my - 0.07, zc), "y", 0.05, 4, 0.01, 0.0, phase=0.785))
    lever = box((x + 0.09, my + 0.12, zc - 0.075), (0.015, 0.2, 0.015)).rotate(V(x + 0.09, my + 0.03, zc), V(x + 0.09, my + 0.03, zc) + Z, -25)
    M.add("ground", "red", lever, cyl(0.014, 0.05, (x + 0.13, my + 0.21, zc - 0.075), "y"))
    M.tag("brake_magnet", "ground", (x, my, zc))


def sheave(M):
    """Traction sheave on its own body: hub with key, web with lightening holes, rim with one U groove
    per rope, flange bolts; shaft with keyway between the pedestal and the gearbox."""
    c = SHEAVE
    xs = np.array([-0.06, -0.03, 0.0, 0.03, 0.06])
    # rim profile revolved about the x axis: rectangle minus round grooves
    w = 0.17
    rim = tube(R + 0.011, R - 0.04, w, c, "x")   # groove centres sit one rope radius above the pitch circle
    for dx in xs:
        groove = cq.Solid.makeTorus(R + 0.0055, 0.0066, V(c[0] + dx, c[1], c[2]), X)
        rim = rim.cut(groove)
    web = cyl(R - 0.035, 0.03, c, "x")
    for k in range(6):
        a = 2 * math.pi * k / 6
        web = web.cut(cyl(0.055, 0.05, (c[0], c[1] + 0.19 * math.sin(a), c[2] + 0.19 * math.cos(a)), "x"))
    hub = tube(0.1, 0.055, 0.2, c, "x")
    M.add("sheave", "ochre", rim, web, hub)
    M.add("sheave", "steel", bolt_circle(c, "x", 0.08, 6, 0.012, 0.1), bolt_circle(c, "x", 0.08, 6, 0.012, -0.1))
    # shaft with a key in its keyway (turns with the sheave)
    shaft = cyl(0.055, 0.62, (c[0] + 0.12, c[1], c[2]), "x").cut(box((c[0] + 0.12, c[1] + 0.05, c[2]), (0.3, 0.02, 0.02)))
    M.add("sheave", "steel", shaft, box((c[0], c[1] + 0.058, c[2]), (0.2, 0.012, 0.016)))
    M.tag("sheave", "sheave", (c[0] - 0.09, c[1] + R, c[2]))


def rotor(M):
    """Worm shaft assembly on the rotor body: shaft with keyways, brake drum with web and hub, flexible
    coupling (two flanges, bolts, rubber ring) to the motor, rescue handwheel on the free end."""
    x, y = ROTOR[0], ROTOR[1]
    zs0, zs1 = SHEAVE[2] - 0.45, MOTOR_Z - 0.2
    M.add("rotor", "steel", cyl(0.03, zs1 - zs0, (x, y, (zs0 + zs1) / 2), "z"))
    drum = tube(DRUM_R, DRUM_R - 0.012, 0.12, (x, y, DRUM_Z), "z").fuse(cyl(DRUM_R - 0.005, 0.015, (x, y, DRUM_Z + 0.05), "z"))
    drum = drum.fuse(tube(0.055, 0.03, 0.12, (x, y, DRUM_Z), "z"))
    M.add("rotor", "steel", drum)
    for k in range(4):                                  # paint marks so the turning is visible
        a = math.pi / 2 * k
        M.add("rotor", "stripe", box((x + (DRUM_R + 0.0005) * math.cos(a), y + (DRUM_R + 0.0005) * math.sin(a), DRUM_Z), (0.02, 0.02, 0.12)).rotate(V(x, y, DRUM_Z), V(x, y, DRUM_Z) + Z, 0))
    zc = DRUM_Z + 0.1
    M.add("rotor", "dark", cyl(0.1, 0.03, (x, y, zc - 0.022), "z"), cyl(0.1, 0.03, (x, y, zc + 0.022), "z"))
    M.add("rotor", "rubber", cyl(0.095, 0.014, (x, y, zc), "z"))
    M.add("rotor", "steel", bolt_circle((x, y, zc), "z", 0.075, 6, 0.01, -0.037), bolt_circle((x, y, zc), "z", 0.075, 6, 0.01, 0.037, phase=0.52))
    zh = SHEAVE[2] - 0.42
    hub = cyl(0.04, 0.05, (x, y, zh), "z")
    ring = cq.Solid.makeTorus(0.16, 0.012, V(x, y, zh), Z)
    spokes = [cyl(0.009, 0.16, (x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), zh), "x").rotate(V(x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), zh), V(x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), zh) + Z, math.degrees(a))
              for a in (0.3, 0.3 + 2 * math.pi / 3, 0.3 + 4 * math.pi / 3)]
    knob = cyl(0.013, 0.07, (x + 0.16 * math.cos(0.3 + math.pi / 3), y + 0.16 * math.sin(0.3 + math.pi / 3), zh - 0.04), "z")
    M.add("rotor", "ochre", hub, ring, *spokes, knob)
    M.add("rotor", "steel", nut_on_stud((x, y, zh - 0.025), -Z, 0.024, 0.01))
    M.tag("drum", "rotor", (x, y + DRUM_R, DRUM_Z))


def slab(M):
    """Machine-room floor slab with real openings for the ropes, the governor rope and the hoistway riser,
    each opening edged by a steel angle collar standing 50 mm above the floor."""
    wx0, wx1 = G["HX0"] - G["WALL"], G["HX1"] + G["WALL"]
    wz0, wz1 = G["HZ0"] - G["WALL"], G["HZ1"] + G["WALL"]
    mx0, mx1, mz0, mz1 = wx0 - 0.4, wx1 + 0.6, wz0 - 0.2, wz1 + 0.5
    s = box(((mx0 + mx1) / 2, MR - 0.15, (mz0 + mz1) / 2), (mx1 - mx0, 0.3, mz1 - mz0))
    # where the counterweight ropes cross the slab: line from the sheave's back side down to the deflector
    sy, sz = SHEAVE[1], SHEAVE[2] - R
    D, rd = G["DEFL"], G["DEFL_R"]
    dz, dy = sz - D[2], sy - D[1]
    d = math.hypot(dz, dy)
    a = math.atan2(dy, dz) - math.acos(rd / d)
    tz, ty = D[2] + rd * math.cos(a), D[1] + rd * math.sin(a)
    zc = tz + (sz - tz) * (MR - 0.15 - ty) / (sy - ty)
    holes = [(G["CAR_X"], G["CAR_Z"], 0.26, 0.12), (G["CAR_X"], zc, 0.26, 0.16),
             (G["GOV"][0] - G["GOV_R"], G["GOV"][2], 0.08, 0.08), (G["GOV"][0] + G["GOV_R"], G["GOV"][2], 0.08, 0.08),
             (G["HX0"] + 0.05, -0.4, 0.1, 0.12)]
    collars = []
    for (hx, hz, w, dd) in holes:
        s = s.cut(box((hx, MR - 0.15, hz), (w, 0.32, dd)))
        if w > 0.09:
            t = 0.005
            for sgn in (-1, 1):
                collars.append(box((hx + sgn * (w / 2 + t / 2), MR + 0.02, hz), (t, 0.05, dd + 2 * t)))
                collars.append(box((hx, MR + 0.02, hz + sgn * (dd / 2 + t / 2)), (w + 2 * t, 0.05, t)))
                collars.append(box((hx + sgn * (w / 2 + 0.02), MR + 0.0025, hz), (0.04, 0.005, dd + 0.08)))
    M.add("ground", "slab", s)
    M.add("ground", "rail", collars)
    return zc


def main():
    M = Model()
    bedplate(M); gearbox(M); motor(M); brake(M); sheave(M); rotor(M)
    zc = slab(M)
    origins = {"ground": (0.0, 0.0, 0.0), "sheave": tuple(SHEAVE), "rotor": tuple(ROTOR)}
    index, tags = M.export(origins, "machine")
    json.dump(dict(parts=index, tags=tags, cw_rope_hole_z=round(zc, 4)), open(os.path.join(OUT, "machine.json"), "w"), indent=1)
    print("total tris", sum(p["tris"] for p in index), "cw rope hole z", round(zc, 3))


if __name__ == "__main__":
    main()
