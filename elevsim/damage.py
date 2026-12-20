"""Visible wear and dirt on the part that causes each fault, so the 3D shows where the culprit is.

build(vis, plant, faults) is called by ElevatorPlant (visuals only). faults is the plant's fault
dict; each entry that is off its healthy value draws its damage, growing with the value:

  brake_mu < 1       oil on the brake drum, a run of oil from the worm-gear seal, a pool on the bedplate
  brake_wear > 0     thinner, glazed linings (rivet heads showing when far gone), brown lining dust
  brake_stick > 0    rust on the brake-arm pivot pins and on the magnet plunger
  brake_spring < 1   the brake springs longer, opened up, with fatigue (temper) colour
  rail_step=(y, m)   a car-rail joint out of line at y, fishplate loose, one bolt missing
  guide_wear > 0     car guide rollers with worn, chunked treads and rubber crumbs
  dirty_sill         debris in the sill groove of one landing (landing dict "dirty_sill" = severity)
  roller_wear        door hanger rollers with flat spots, rubber dust on the door track

Everything goes through detail_hw._Hw (one mesh per body and colour), and every record carries
rec["dmg"] = <key> so the web viewer shows it only in that fault's scenario. Small faults are drawn
a bit larger than life (a 2 mm rail step is drawn as 6 mm) so they can be seen; the scale is below.
"""
import math
from . import geometry as G
from .detail_hw import _Hw, _axis_rot

# full-scale values: the damage is drawn at its largest when the parameter reaches these
BRAKE_WEAR_FULL_M = 0.003       # lining lost
BRAKE_MU_FULL = 0.5             # friction left (oil)
BRAKE_SPRING_FULL = 0.5         # spring force left
BRAKE_STICK_FULL_N = 200.0      # pivot / plunger friction
RAIL_STEP_DRAW = 3.0            # a rail step is drawn this many times larger
RAIL_JOINT_Y = 11.0             # default joint height if faults.RAIL_JOINT_Y is not there

G.COL.update(oil=G._c(0x2e2210), oil_wet=G._c(0x4a3514), dust=G._c(0x8a5a3c), glaze=G._c(0x3a2418),
             rust=G._c(0x8b3a12), rust_light=G._c(0xb5651d), fatigue=G._c(0x5f7fa8), grime=G._c(0x4b4436),
             debris=G._c(0xcfc8b8), worn=G._c(0xa9a49a), paper=G._c(0xe9e4d4))


def _rng(seed):
    """Small deterministic generator (same damage every run, no numpy state touched)."""
    s = [seed * 2654435761 % 4294967296 or 1]
    def r():
        s[0] = (1103515245 * s[0] + 12345) % 2147483648
        return s[0] / 2147483648
    return r


def _sev(f):
    """Severity 0..1 of every damage key from the plant's fault values."""
    out = {}
    clamp = lambda x: max(0.0, min(1.0, x))
    bw = f.get("brake_wear", 0.0)
    out["brake_wear"] = clamp(bw / BRAKE_WEAR_FULL_M if bw < 0.02 else bw)    # metres, or already a 0..1 fraction
    out["brake_mu"] = clamp((1 - f.get("brake_mu", 1.0)) / (1 - BRAKE_MU_FULL))
    out["brake_spring"] = clamp((1 - f.get("brake_spring", 1.0)) / (1 - BRAKE_SPRING_FULL))
    out["brake_stick"] = clamp(f.get("brake_stick", 0.0) / BRAKE_STICK_FULL_N)
    out["guide_wear"] = clamp(f.get("guide_wear", 0.0))
    out["roller_wear"] = clamp(f.get("roller_wear", f.get("flat_spot_amp", 0.0) / 25.0))
    return out


class _D(_Hw):
    def __init__(self, vis, body, name, key):
        super().__init__(vis, body, name, prefix=f"hw_dmg_{key}", extra={"dmg": key})


# ---------------- brake (machine room) ----------------
def _brake(vis, plant, s):
    x, y, zc, R = G.ROTOR[0], G.ROTOR[1], G.DRUM_Z, G.DRUM_R
    base_y = G.MR + 0.28                       # top of the bedplate (cad/machine.py BASE)
    bracket_top = y - 0.3                      # top of the brake base bracket
    ground, rotor = plant.ground, plant.rotor

    if s["brake_mu"] > 0:
        k = s["brake_mu"]
        r = _rng(11)
        d = _D(vis, rotor, "rotor", "brake_mu")
        # oil film in patches on the drum rim (it turns with the drum)
        n = int(30 + 70 * k)
        a0 = 2 * math.pi * r()
        for i in range(n):
            a = a0 + (1.2 + 2.5 * k) * (r() - 0.5)       # one wet sector of the rim, wider when worse
            w = 0.012 + 0.012 * r()
            zz = zc - 0.05 + 0.1 * r()
            p = (x + (R + 0.0008) * math.cos(a), y + (R + 0.0008) * math.sin(a), zz)
            d.box((0.0016, w, 0.02 + 0.05 * r() * k), p, "oil_wet" if r() < 0.5 else "oil", _axis_rot("z", a))
        d.flush()
        g = _D(vis, ground, "ground", "brake_mu")
        # run of oil from the worm shaft seal (rear end of the worm barrel) down the barrel and bracket
        zs = zc - 0.1 + 0.03
        top = (x - 0.02, y - 0.115, zs)
        pts = [top, (x - 0.025, y - 0.2, zs + 0.01), (x - 0.03, bracket_top + 0.005, zs + 0.03),
               (x - 0.03, base_y + 0.003, zs + 0.06)]
        for a_, b_ in zip(pts, pts[1:]):
            g.seg(a_, b_, 0.004 + 0.004 * k, "oil_wet")
        g.cyl(0.13 + 0.025 * k, 0.004, (x, y, zs), "z", "oil")            # wet ring round the seal
        # pool on the bedplate, a few overlapping flat blobs
        for i in range(5):
            rr = (0.05 + 0.12 * k) * (0.5 + 0.5 * r())
            g.cyl(rr, 0.002, (x - 0.03 + 0.12 * (r() - 0.5) * k, base_y + 0.001 + 0.0004 * i, zs + 0.08 + 0.1 * (r() - 0.5) * k), "y",
                  "oil" if i % 2 else "oil_wet")
        g.flush()

    if s["brake_wear"] > 0:
        k = s["brake_wear"]
        for name, sgn in (("shoe_a", 1), ("shoe_b", -1)):
            b = plant.bodies[name]; p = b.GetPos()
            d = _D(vis, b, name, "brake_wear")
            # the lining is the rubber box x in p.x +- 0.02 (drum side at p.x - sgn*0.02): cover the
            # back of it with steel so the lining left reads thinner
            left = 0.04 * (1 - 0.8 * k)
            cover = 0.04 - left
            d.box((cover + 0.0005, 0.2215, 0.1215), (p.x + sgn * (0.02 - cover / 2), p.y, p.z), "steel")
            # glazed, scored drum face
            face = p.x - sgn * (0.02 + 0.0006)
            d.box((0.001, 0.2, 0.1), (face, p.y, p.z), "glaze")
            for j in range(int(3 + 5 * k)):
                d.box((0.0012, 0.2, 0.003), (face - sgn * 0.0002, p.y, p.z - 0.045 + 0.09 * j / max(1, int(2 + 5 * k))), "worn")
            if k > 0.6:                               # lining down to the rivets
                for dy in (-0.07, 0.0, 0.07):
                    for dz in (-0.03, 0.03):
                        d.sph(0.005, (face - sgn * 0.0005, p.y + dy, p.z + dz), "bronze")
            d.flush()
        g = _D(vis, ground, "ground", "brake_wear")
        r = _rng(23)
        for i in range(int(40 + 140 * k)):            # fine lining dust under the drum, heaped in the middle
            u_ = (r() + r() + r()) / 3 - 0.5
            px = x + 2.2 * R * u_
            pz = zc + 0.12 * (r() - 0.5)
            h = (0.001 + 0.004 * k) * (1 - 2 * abs(u_)) + 0.0008
            sz = 0.003 + 0.006 * r()
            g.box((sz, h, sz), (px, bracket_top + h / 2, pz), "dust", _axis_rot("y", r() * 3))
        g.box((0.4, 0.001, 0.13), (x, bracket_top + 0.0005, zc), "dust")
        for sx in (-1, 1):                            # dust film on the outer faces of the shoe arms
            for sz in (-1, 1):
                g.box((0.046, 0.06 + 0.14 * k, 0.0015), (x + sx * (R + 0.075), y - 0.1, zc + sz * 0.0342), "dust")
        g.flush()

    if s["brake_stick"] > 0:
        k = s["brake_stick"]
        g = _D(vis, ground, "ground", "brake_stick")
        r = _rng(37)
        for sx in (-1, 1):
            ax = x + sx * (R + 0.075)
            for py in (y - 0.28, y + 0.2):                          # pivot pin and spring-rod pin
                g.cyl(0.0135 + 0.002 * k, 0.07 + 0.03 * k, (ax, py, zc), "z", "rust")
                for i in range(int(4 + 10 * k)):
                    a = 2 * math.pi * r()
                    g.sph(0.003 + 0.003 * k * r(), (ax + 0.015 * math.cos(a), py + 0.015 * math.sin(a), zc + 0.05 * (r() - 0.5) * 2), "rust_light")
        my = y + 0.3
        g.cyl(0.0135 + 0.002 * k, 0.09, (x, my - 0.12, zc), "y", "rust")           # magnet plunger
        for i in range(int(3 + 8 * k)):
            a = 2 * math.pi * r()
            g.sph(0.003 + 0.003 * k * r(), (x + 0.014 * math.cos(a), my - 0.16 + 0.08 * r(), zc + 0.014 * math.sin(a)), "rust_light")
        g.box((0.05 + 0.05 * k, 0.002, 0.05 + 0.04 * k), (x, my - 0.165, zc), "rust")   # rust stain under the plunger
        g.flush()

    if s["brake_spring"] > 0:
        k = s["brake_spring"]
        g = _D(vis, ground, "ground", "brake_spring")
        for sx in (-1, 1):
            ax = x + sx * (R + 0.075)
            L = 0.08 * (1 + 0.3 * k)
            turns = 5
            n = turns * 10
            start = ax + sx * 0.012
            pts = [(start + sx * L * i / n, y + 0.2 + 0.0285 * math.cos(2 * math.pi * i / 10), zc + 0.0285 * math.sin(2 * math.pi * i / 10))
                   for i in range(n + 1)]
            for a_, b_ in zip(pts, pts[1:]):
                g.seg(a_, b_, 0.0052, "fatigue")
        g.flush()


# ---------------- hoistway ----------------
def _rail_step(vis, plant, f):
    from . import faults as F
    rs = f.get("rail_step")
    if not rs:
        return
    yj, step = (rs if isinstance(rs, (tuple, list)) else (getattr(F, "RAIL_JOINT_Y", RAIL_JOINT_Y), float(rs)))
    if abs(step) < 1e-5:
        return
    e = max(0.003, abs(step) * RAIL_STEP_DRAW) * (1 if step >= 0 else -1)
    g = _D(vis, plant.ground, "ground", "rail_step")
    rx, sgn, z = G.CAR_RAIL_X[0], 1, G.CAR_Z
    L = 0.5
    # upper rail length out of line by e (towards the car), a dark gap at the joint
    g.box((0.0655, L, 0.0165), (rx + sgn * 0.032 + e, yj + L / 2 + 0.002, z), "rail")
    g.box((0.0125, L, 0.0905), (rx - sgn * 0.006 + e, yj + L / 2 + 0.002, z), "rail")
    g.box((0.08, 0.004, 0.1), (rx + sgn * 0.02, yj, z), "dark")
    # loose fishplate behind the flange: stands off and is turned, one bolt gone
    fp = rx - sgn * 0.012 - 0.012
    g.box((0.012, 0.3, 0.09), (fp, yj, z), "rust", _axis_rot("x", 0.06))
    for i, dy in enumerate((-0.1, -0.035, 0.035, 0.1)):
        for sz in (-1, 1):
            if i == 3 and sz == 1:
                g.cyl(0.006, 0.003, (rx + sgn * 0.0065, yj + dy, z + sz * 0.03), "x", "dark")      # empty hole
                continue
            g.hexnut((rx + sgn * 0.0055 + (0.006 if i >= 2 else 0.0), yj + dy, z + sz * 0.03), "x", 0.016, 0.011, "rust_light")
    # the missing nut lies on the bracket below
    yb = max(fb for fb in (fl * G.FH + 1.4 for fl in range(G.FLOORS + 1)) if fb < yj)
    g.hexnut((rx - 0.1, yb + 0.012, z - 0.02), "y", 0.016, 0.011, "rust_light")
    g.flush()


def _guides(vis, plant, k):
    car = plant.car; y0 = car.GetPos().y
    d = _D(vis, car, "car", "guide_wear")
    r = _rng(53)
    for rx, sgn, gy in [(G.CAR_RAIL_X[0], 1, 3.12), (G.CAR_RAIL_X[1], -1, 3.12), (G.CAR_RAIL_X[0], 1, -0.42), (G.CAR_RAIL_X[1], -1, -0.42)]:
        c = (rx + sgn * 0.105, gy + y0, G.CAR_Z)
        # worn tread: lighter rubber band, chunks out of it
        d.cyl(0.0405, 0.026, c, "z", "worn")
        for i in range(int(2 + 6 * k)):
            a = 2 * math.pi * r()
            d.box((0.012 + 0.01 * k, 0.006 + 0.004 * k, 0.03), (c[0] + 0.039 * math.cos(a), c[1] + 0.039 * math.sin(a), c[2]), "dark", _axis_rot("z", a))
        # crumbs on the guide housing
        for i in range(int(4 + 12 * k)):
            d.box((0.004, 0.003, 0.004), (rx + sgn * (0.09 + 0.08 * r()), gy + y0 + 0.091, G.CAR_Z + 0.2 * (r() - 0.5)), "rubber")
    d.flush()
    # black rubber marks on the rail blades where the rollers run, in patches along the hoistway
    g = _D(vis, plant.ground, "ground", "guide_wear")
    y_lo, y_hi = G.PIT + 0.5, G.MR - 1.0
    for rx, sgn in ((G.CAR_RAIL_X[0], 1), (G.CAR_RAIL_X[1], -1)):
        y_ = y_lo
        while y_ < y_hi:
            L = 0.3 + 1.2 * r()
            if r() < 0.35 + 0.6 * k:
                g.box((0.0015, L, 0.012), (rx + sgn * 0.0655, y_ + L / 2, G.CAR_Z), "rubber")          # blade tip
                for sz in (-1, 1):
                    g.box((0.05, L * (0.5 + 0.5 * r()), 0.0012), (rx + sgn * 0.035, y_ + L / 2, G.CAR_Z + sz * 0.0086), "rubber")
            y_ += L + 0.2 * r()
    g.flush()


def _sill(vis, plant):
    for fl, L in enumerate(plant.landings):
        k = L.get("dirty_sill", 0.0)
        if k <= 0:
            continue
        g = _D(vis, plant.ground, "ground", "dirty_sill")
        r = _rng(71 + fl)
        y = fl * G.FH + 0.03
        z = G.LANDING_Z + 0.01
        for i in range(int(10 + 40 * k)):
            px = -0.38 + 0.45 * r() ** 1.5            # most of it where the door ends its closing stroke
            s_ = 0.003 + 0.008 * r()
            g.box((s_, s_ * 0.8, s_), (px, y + s_ * 0.4, z + 0.03 * (r() - 0.5)), "grime" if r() < 0.6 else "debris", _axis_rot("y", r() * 3))
        g.cyl(0.004, 0.03, (-0.25, y + 0.004, z), "x", "paper")             # cigarette butt
        g.box((0.04, 0.001, 0.03), (-0.1, y + 0.002, z + 0.01), "paper", _axis_rot("y", 0.5))
        g.box((0.6, 0.0015, 0.06), (-0.1, y + 0.0008, z), "grime")
        g.flush()


def _rollers(vis, plant, k):
    for i, rb in enumerate(plant.rollers):
        p = rb.GetPos()
        d = _D(vis, rb, f"roller{i}", "roller_wear")
        R = G.ROLLER_R
        for a in (0.4, 0.4 + 2.3):                   # two flat spots, shiny where they knock
            ch = 0.008 + 0.012 * k
            d.box((ch, 0.0012, 0.031), (p.x + (R + 0.0006) * math.cos(a), p.y + (R + 0.0006) * math.sin(a), p.z), "worn", _axis_rot("z", a + math.pi / 2))
        d.flush()
    car = plant.car; y0 = car.GetPos().y
    d = _D(vis, car, "car", "roller_wear")
    r = _rng(89)
    for j in range(int(10 + 30 * k)):               # rubber dust on the door track
        d.box((0.004, 0.0015, 0.004), (G.CAR_X - 0.8 + 1.6 * r(), 2.4 + y0 + 0.0158, G.DOOR_Z - 0.02 + 0.03 * (r() - 0.5)), "rubber")
    d.flush()


def build(vis, plant, faults):
    if vis is None:
        return
    f = dict(faults or {})
    s = _sev(f)
    _brake(vis, plant, s)
    _rail_step(vis, plant, f)
    if s["guide_wear"] > 0:
        _guides(vis, plant, s["guide_wear"])
    _sill(vis, plant)
    if s["roller_wear"] > 0:
        _rollers(vis, plant, s["roller_wear"])
