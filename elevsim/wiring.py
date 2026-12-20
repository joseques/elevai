"""Cables, cable tray and ducts, the controller cabinet, and the kit's real hookups, plus every box
that opens.

Everything here is a Chrono visual shape on the body it is fixed to (ground, car or counterweight).
Each box lid and the cabinet door is its own Chrono body, hinged to its box by a rotation motor
(ElevatorPlant.add_lid), so opening one is a joint motion inside the simulation, not an animation.

The controller is a generic microprocessor controller with a VVVF drive for a geared traction
lift, wired the usual way: field cables from the machine come down from the cable tray into the
top of the cabinet, hoistway and supply cables come up through the floor; everything lands on
terminal strip X1 at the bottom of the mounting plate; the safety chain runs in series through
every switch. Terminal names follow common practice. The exact numbering depends on the
controller brand, so the kit's taps are listed by signal (TERMINALS) and have to be checked
against the real wiring diagram of each controller before connecting anything.

The kit only listens:
- controller tap (DIN module on X1's rail): 16 thin orange wires to the X1 terminals of the
  signals it reads, plus 24 V / 0 V for its own supply; one cable up to the base unit.
- hoist clamp: split-core current sensor around phase U between the drive and the motor cable.
- base unit on the machine-room wall: tap cable and clamp lead in, radio out.
- car module on the car roof: fed from the car-top box (car lighting circuit), split-core clamp
  around the door operator's supply L wire inside that box, accelerometer puck on the crosshead.
- door accelerometer, counterweight module (battery) and pit module (pit socket): radio only.
"""
import math
from . import geometry as G

MR = G.MR
X0, X1, Z0, Z1 = G.MR_IN
CEIL = MR + G.MRH
# cable tray: run A along x by the back wall, run B along z over the machine
TRAY_Y, TRAY_W = MR + 2.25, 0.2
TRAY_Z, TRAY_X = Z0 + 0.2, 1.25
LANES = dict(motor=-0.06, brake=-0.025, enc=-0.005, kit=0.035, clamp=0.06)
# controller cabinet against the left wall, door hinged on its +z edge
CAB = dict(x0=X0, x1=X0 + 0.3, z0=-1.35, z1=-0.55, y0=MR + 0.1, y1=MR + 1.9)
PLATE = X0 + 0.035               # front face of the mounting plate
# kit base unit on the back wall, right of the cabinet
BASE, BASE_S = (-0.8, MR + 1.45, Z0 + 0.06), (0.3, 0.22, 0.12)

# X1: (terminal, what it carries, wire colour, kit signal read on it or "")
TERMINALS = [
    ("L1", "Alimentación 3x380 V, fase 1", "c_brown", ""), ("L2", "Alimentación, fase 2", "c_black", ""),
    ("L3", "Alimentación, fase 3", "c_gray", ""), ("N", "Neutro", "c_lblue", ""), ("PE", "Tierra", "c_ye", ""),
    ("U", "Motor de tracción U", "c_brown", ""), ("V", "Motor de tracción V", "c_black", ""), ("W", "Motor de tracción W", "c_gray", ""),
    ("PE", "Tierra del motor", "c_ye", ""), ("B+", "Bobina del freno +", "red", ""), ("B-", "Bobina del freno -", "red", ""),
    ("+24", "Comando +24 V", "c_blue", "alimentación del kit"), ("0V", "Comando 0 V", "c_lblue", "alimentación del kit"),
    ("S1", "Serie: limitador de velocidad", "red", ""), ("S2", "Serie: stop del foso", "red", ""),
    ("S3", "Serie: finales de carrera", "red", ""), ("S4", "Serie: cerraduras de piso", "red", ""),
    ("S5", "Serie: contacto de puerta de cabina", "red", ""), ("S6", "Serie: stop del techo de cabina", "red", ""),
    ("SUB", "Orden subir (bobina K1)", "c_blue", "dir_up"), ("BAJ", "Orden bajar (bobina K2)", "c_blue", "dir_down"),
    ("FR", "Liberar freno (bobina KB)", "c_blue", "brake_release"), ("ZP", "Zona de puerta (sensor magnético)", "c_blue", "door_zone"),
    ("P1", "Piso, bit 1", "c_blue", "floor"), ("P2", "Piso, bit 2", "c_blue", "floor"), ("P4", "Piso, bit 4", "c_blue", "floor"),
    ("RS", "Cambio de velocidad, subida", "c_blue", ""), ("RB", "Cambio de velocidad, bajada", "c_blue", ""),
    ("PES", "Pesacargas 0-10 V", "c_blue", "load_kg"), ("EA", "Encoder canal A", "c_green", ""), ("EB", "Encoder canal B", "c_green", ""),
    ("AP", "Orden abrir puerta", "c_blue", "cmd_open"), ("CP", "Orden cerrar puerta", "c_blue", "cmd_close"),
    ("PA", "Puerta abierta", "c_blue", "door_opened"), ("PC", "Puerta cerrada", "c_blue", "door_closed"),
    ("OB", "Obstáculo / reapertura", "c_blue", "obstacle"), ("CL", "Cortina de luz", "c_blue", "light_curtain"),
    ("LC", "Luz de cabina, fase", "red", ""), ("LN", "Luz de cabina, neutro", "c_lblue", ""), ("AL", "Alarma", "c_blue", ""),
]
T_PITCH, T_Z0 = 0.0102, -1.265


def _P(d):
    """x of the centre of a part of depth d mounted on the cabinet plate."""
    return PLATE + d / 2


class Box:
    """Five walls on the parent body and a lid that is its own body, hinged on one edge of the open face.

    face, hinge: (axis index, sign). The lid opens outwards by open_deg."""

    def __init__(self, plant, vis, parent, key, label, centre, size, color, face, hinge, open_deg=105.0,
                 t=0.004, tag=None, lid_color=None, mass=0.3):
        self.c, self.s, self.t = centre, size, t
        pname = parent.GetName()
        i, s = face
        j, h = hinge
        for ax in range(3):
            for sg in (-1, 1):
                if (ax, sg) == (i, s):
                    continue
                pos = list(centre); pos[ax] += sg * (size[ax] / 2 - t / 2)
                sz = list(size); sz[ax] = t
                vis.box(parent, pname, sz, pos, color, tag if (ax, sg) == (i, -s) else None)
                vis.shapes[pname][-1]["k"] = key
        hp = list(centre); hp[i] += s * size[i] / 2; hp[j] += h * size[j] / 2
        k = 3 - i - j
        e = lambda a, sg=1: [sg if q == a else 0 for q in range(3)]
        a, u, n = e(k), e(j, -h), e(i, s)
        cross = [a[1] * u[2] - a[2] * u[1], a[2] * u[0] - a[0] * u[2], a[0] * u[1] - a[1] * u[0]]
        sign = 1 if sum(cross[q] * n[q] for q in range(3)) > 0 else -1
        self.lid = plant.add_lid(key, label, parent, tuple(hp), "xyz"[k], sign * math.radians(open_deg), mass)
        self.lname = self.lid.GetName()
        lp = list(centre); lp[i] += s * (size[i] / 2 + t / 2)
        ls = list(size); ls[i] = t
        vis.box(self.lid, self.lname, ls, lp, lid_color or color)
        self.vis, self.face = vis, face

    def on_lid(self, size, pos, color):
        """Extra shape on the lid (handle, label), given in global coordinates with the lid closed."""
        self.vis.box(self.lid, self.lname, size, pos, color)

    def outer(self, sign_axis=None):
        return self.c


# ----------------------------------------------------------------------------------------------
def build(vis, plant, y0):
    _cabinet(vis, plant)
    _machine_room(vis, plant)
    _hoistway(vis, plant)
    _car(vis, plant, y0)
    _counterweight(vis, plant)


def _cable(vis, body, name, pts, r, color, tag=None, glands=()):
    vis.run(body, name, pts, r, color, tag)
    for k in glands:    # cable gland where the cable enters a box: a short dark sleeve at that end
        a, b = pts[0 if k == 0 else -1], pts[1 if k == 0 else -2]
        L = math.dist(a, b)
        if L > 1e-6:
            f = min(0.02 / L, 1.0)
            vis.seg(body, name, a, tuple(a[q] + (b[q] - a[q]) * f for q in range(3)), r + 0.005, "dark")


# ---------------- controller cabinet ----------------
def _cabinet(vis, plant):
    g, n = plant.ground, "ground"
    S = lambda size, pos, c, tag=None: vis.box(g, n, size, pos, c, tag)
    c = CAB
    cx, cz = (c["x0"] + c["x1"]) / 2, (c["z0"] + c["z1"]) / 2
    S((c["x1"] - c["x0"], 0.1, c["z1"] - c["z0"]), (cx, MR + 0.05, cz), "dark")                     # plinth
    box = Box(plant, vis, g, "tablero", "Tablero de control", (cx, (c["y0"] + c["y1"]) / 2, cz),
              (c["x1"] - c["x0"], c["y1"] - c["y0"], c["z1"] - c["z0"]), "cabinet", (0, 1), (2, 1),
              open_deg=100, t=0.015, tag="controller", mass=6.0)
    yc = (c["y0"] + c["y1"]) / 2
    box.on_lid((0.03, 0.13, 0.025), (c["x1"] + 0.03, yc, c["z0"] + 0.07), "dark")                    # handle
    box.on_lid((0.003, 0.09, 0.12), (c["x1"] + 0.0165, yc + 0.55, cz), "white")                        # name plate
    box.on_lid((0.003, 0.07, 0.07), (c["x1"] + 0.0165, yc + 0.42, cz), "red")                          # danger label
    box.on_lid((0.03, 0.34, 0.26), (c["x1"] - 0.015, yc + 0.2, cz), "dark")                            # drawing pocket (inside)
    box.on_lid((0.012, 0.3, 0.21), (c["x1"] - 0.032, yc + 0.24, cz), "white")                          # wiring diagram
    # mounting plate, wire ducts
    S((0.01, 1.7, 0.74), (PLATE - 0.005, yc, cz), "steel")
    for zd in (-1.3, -0.6):
        S((0.06, 1.62, 0.045), (_P(0.06), MR + 1.0, zd), "duct")
    for yd in (MR + 1.38, MR + 0.9, MR + 0.44):
        S((0.06, 0.045, 0.655), (_P(0.06), yd, -0.95), "duct")
    # VVVF drive (top left): body, keypad and display, vents, motor terminals on top
    dx = _P(0.2)
    S((0.2, 0.3, 0.28), (dx, MR + 1.57, -1.11), "drive")
    S((0.01, 0.07, 0.05), (dx + 0.105, MR + 1.64, -1.06), "dark"); S((0.002, 0.022, 0.036), (dx + 0.111, MR + 1.655, -1.06), "light")
    for k in range(5):
        S((0.002, 0.006, 0.14), (dx + 0.101, MR + 1.47 + k * 0.014, -1.15), "dark")
    for k, zt in enumerate((-1.2, -1.16, -1.12, -1.08)):
        S((0.03, 0.012, 0.024), (dx + 0.05, MR + 1.726, zt), "steel")
    # controller board (top right) on standoffs: chips, plugs, LEDs, wires down into the duct
    S((0.004, 0.3, 0.28), (PLATE + 0.018, MR + 1.6, -0.79), "pcb")
    for (yy, zz, sy, sz) in ((1.66, -0.86, 0.05, 0.05), (1.66, -0.76, 0.03, 0.05), (1.58, -0.83, 0.025, 0.025), (1.58, -0.72, 0.04, 0.03), (1.69, -0.69, 0.02, 0.04)):
        S((0.005, sy, sz), (PLATE + 0.022, MR + yy, zz), "chip")
    for k in range(6):
        S((0.018, 0.012, 0.035), (PLATE + 0.03, MR + 1.465, -0.9 + k * 0.042), "c_green")
        for w in range(2):
            vis.seg(g, n, (PLATE + 0.03, MR + 1.459, -0.912 + k * 0.042 + w * 0.024), (PLATE + 0.03, MR + 1.402, -0.912 + k * 0.042 + w * 0.024), 0.0014, "c_blue")
    for k in range(8):
        S((0.004, 0.004, 0.004), (PLATE + 0.022, MR + 1.73, -0.9 + k * 0.012), "light" if k % 3 else "red")
    # middle DIN rail: contactors K1 K2 KB KM, breakers, 24 V supply, relays, brake rectifier, phase relay
    S((0.008, 0.035, 0.64), (PLATE + 0.004, MR + 1.15, -0.95), "steel")
    for k in range(4):
        z = -1.25 + k * 0.05
        S((0.11, 0.085, 0.045), (_P(0.11), MR + 1.15, z), "terminal")
        S((0.002, 0.03, 0.03), (PLATE + 0.111, MR + 1.15, z), "dark")
        S((0.012, 0.006, 0.03), (PLATE + 0.1, MR + 1.196, z), "white")
        for w, col in ((-0.014, "c_black"), (0.0, "c_black"), (0.014, "c_black")):
            vis.seg(g, n, (PLATE + 0.07, MR + 1.193, z + w), (PLATE + 0.07, MR + 1.357, z + w), 0.0022, col)
            vis.seg(g, n, (PLATE + 0.07, MR + 1.107, z + w), (PLATE + 0.07, MR + 0.923, z + w), 0.0022, col)
        vis.seg(g, n, (PLATE + 0.09, MR + 1.193, z + 0.018), (PLATE + 0.09, MR + 1.357, z + 0.018), 0.0014, "c_blue")
    for k, (z, w) in enumerate(((-1.025, 0.054), (-0.98, 0.018), (-0.962, 0.018))):
        S((0.075, 0.09, w), (_P(0.075), MR + 1.15, z), "white")
        S((0.012, 0.022, w * 0.6), (PLATE + 0.08, MR + 1.15, z), "dark")
    S((0.11, 0.09, 0.05), (_P(0.11), MR + 1.15, -0.92), "terminal"); S((0.002, 0.012, 0.012), (PLATE + 0.111, MR + 1.17, -0.91), "light")
    for k in range(6):
        S((0.07, 0.075, 0.016), (_P(0.07), MR + 1.15, -0.885 + k * 0.018), "c_blue")
        vis.seg(g, n, (PLATE + 0.04, MR + 1.188, -0.885 + k * 0.018), (PLATE + 0.04, MR + 1.357, -0.885 + k * 0.018), 0.0014, "c_blue")
    S((0.06, 0.07, 0.03), (_P(0.06), MR + 1.15, -0.76), "dark")
    S((0.08, 0.08, 0.022), (_P(0.08), MR + 1.15, -0.72), "terminal")
    # bottom DIN rail: terminal strip X1 with its field wires, end stops, label; the kit's controller tap
    S((0.008, 0.035, 0.64), (PLATE + 0.004, MR + 0.68, -0.95), "steel")
    tx = _P(0.05)
    S((0.045, 0.07, 0.006), (tx, MR + 0.68, T_Z0 - 0.009), "dark")
    S((0.002, 0.03, 0.1), (PLATE + 0.062, MR + 0.865, T_Z0 + 0.04), "white")
    tz = {}
    for k, (name, _, col, sig) in enumerate(TERMINALS):
        z = T_Z0 + k * T_PITCH
        tz[k] = z
        body = "c_blue" if name in ("N", "0V", "LN") else ("c_ye" if name == "PE" else "terminal")
        S((0.05, 0.065, 0.0092), (tx, MR + 0.68, z), body)
        S((0.004, 0.008, 0.0092), (PLATE + 0.052, MR + 0.705, z), "white")       # marker
        vis.seg(g, n, (tx - 0.008, MR + 0.713, z), (tx - 0.008, MR + 0.878, z), 0.0017, col)
        vis.seg(g, n, (tx - 0.008, MR + 0.647, z), (tx - 0.008, MR + 0.462, z), 0.0017, col)
    zend = T_Z0 + len(TERMINALS) * T_PITCH
    S((0.045, 0.07, 0.006), (tx, MR + 0.68, zend - 0.002), "dark")
    # controller tap: yellow DIN module, two rows of green plugs on top, 16 orange wires into the duct
    # and out again at the terminals it reads, RJ45 port for the cable to the base unit
    kz = -0.8
    S((0.065, 0.09, 0.07), (_P(0.065), MR + 0.68, kz), "kit", "kit_tap")
    S((0.002, 0.025, 0.05), (PLATE + 0.066, MR + 0.7, kz), "white")
    S((0.003, 0.006, 0.006), (PLATE + 0.066, MR + 0.668, kz + 0.025), "light")
    S((0.006, 0.016, 0.018), (PLATE + 0.067, MR + 0.652, kz - 0.01), "dark")
    taps = [k for k, t in enumerate(TERMINALS) if t[3]]
    for row, xr in enumerate((PLATE + 0.02, PLATE + 0.045)):
        S((0.018, 0.012, 0.066), (xr, MR + 0.731, kz), "c_green")
    for m, k in enumerate(taps):
        xr = PLATE + 0.02 if m < 8 else PLATE + 0.045
        zp = kz - 0.028 + (m % 8) * 0.008
        vis.seg(g, n, (xr, MR + 0.737, zp), (xr, MR + 0.878, zp), 0.0013, "c_orange")
        vis.seg(g, n, (tx + 0.012, MR + 0.878, tz[k]), (tx + 0.012, MR + 0.716, tz[k]), 0.0013, "c_orange")
    # field cables up from the floor into the bottom duct (hoistway riser, governor, supply)
    for z, r, col in ((-1.2, 0.009, "c_gray"), (-1.1, 0.007, "c_black"), (-1.0, 0.006, "c_gray"), (-0.9, 0.011, "c_black"), (-0.8, 0.005, "c_gray")):
        vis.seg(g, n, (PLATE + 0.03, c["y0"] + 0.016, z), (PLATE + 0.03, MR + 0.418, z), r, col)
    # motor cable from the top gland to the drive: sheath, then U V W PE; the kit clamp around U
    gx = PLATE + 0.15
    _cable(vis, g, n, [(gx, c["y1"] - 0.005, -1.26), (gx, MR + 1.8, -1.2)], 0.012, "c_black")
    for zt, col in zip((-1.2, -1.16, -1.12, -1.08), ("c_brown", "c_black", "c_gray", "c_ye")):
        vis.run(g, n, [(gx, MR + 1.8, -1.2 + (zt + 1.16) * 0.3), (dx + 0.05, MR + 1.75, zt), (dx + 0.05, MR + 1.732, zt)], 0.0045, col)
    cu = ((gx + dx + 0.05) / 2, MR + 1.772, -1.2)
    for (sx, sz, px, pz) in ((0.04, 0.01, 0, -0.015), (0.04, 0.01, 0, 0.015), (0.01, 0.02, -0.015, 0), (0.01, 0.02, 0.015, 0)):
        vis.box(g, n, (sx, 0.024, sz), (cu[0] + px, cu[1], cu[2] + pz), "kit", "kit_clamp" if pz == -0.015 else None)
    # clamp lead and tap cable go up through their own glands to the tray, then to the base unit
    vis.run(g, n, [(cu[0] + 0.02, cu[1], cu[2]), (cu[0] + 0.05, MR + 1.82, -1.05), (gx - 0.02, MR + 1.84, -0.69), (gx - 0.02, c["y1"], -0.68)], 0.0025, "c_kit")
    port = (PLATE + 0.072, MR + 0.652, kz - 0.01)
    vis.run(g, n, [port, (PLATE + 0.12, MR + 0.64, kz - 0.01), (PLATE + 0.16, MR + 0.66, -0.64), (PLATE + 0.16, MR + 1.84, -0.635), (PLATE + 0.16, c["y1"], -0.63)], 0.004, "c_kit")
    # brake and encoder cables in from the top: brake into the left duct, encoder to the board
    vis.run(g, n, [(PLATE + 0.08, c["y1"], -1.215), (PLATE + 0.04, MR + 1.84, -1.28), (PLATE + 0.03, MR + 1.815, -1.3)], 0.006, "c_gray")
    vis.run(g, n, [(PLATE + 0.1, c["y1"], -1.15), (PLATE + 0.06, MR + 1.82, -1.0), (PLATE + 0.03, MR + 1.76, -0.88), (PLATE + 0.026, MR + 1.75, -0.86)], 0.004, "c_green")


# ---------------- machine room: tray, cables to the machine, base unit, main switch, trunking ----------------
def _lay(r): return TRAY_Y - 0.017 + r


def _tray_path(lane, r, x_from, to_z=None, to_x=None):
    """Points along the tray for a cable in its lane: run A from x_from, then (if to_z) the corner and run B."""
    o, y = LANES[lane], _lay(r)
    pts = [(x_from, y, TRAY_Z + o)]
    if to_z is not None:
        pts += [(TRAY_X - o, y, TRAY_Z + o), (TRAY_X - o, y, to_z)]
    elif to_x is not None:
        pts += [(to_x, y, TRAY_Z + o)]
    return pts


def _machine_room(vis, plant):
    g, n = plant.ground, "ground"
    S = lambda size, pos, c, tag=None: vis.box(g, n, size, pos, c, tag)
    # ladder cable tray hung from the ceiling on threaded rods
    w, y = TRAY_W, TRAY_Y
    xa0, xa1 = X0 + 0.1, TRAY_X + w / 2
    S((xa1 - xa0, 0.05, 0.004), ((xa0 + xa1) / 2, y, TRAY_Z - w / 2), "steel")
    S((TRAY_X - w / 2 - xa0, 0.05, 0.004), ((xa0 + TRAY_X - w / 2) / 2, y, TRAY_Z + w / 2), "steel")
    zb1 = 1.15
    S((0.004, 0.05, zb1 - (TRAY_Z - w / 2)), (TRAY_X + w / 2, y, (zb1 + TRAY_Z - w / 2) / 2), "steel")
    S((0.004, 0.05, zb1 - (TRAY_Z + w / 2)), (TRAY_X - w / 2, y, (zb1 + TRAY_Z + w / 2) / 2), "steel")
    x = xa0 + 0.05
    while x < xa1:
        S((0.025, 0.008, w), (x, y - 0.021, TRAY_Z), "steel"); x += 0.25
    z = TRAY_Z + w / 2 + 0.1
    while z < zb1:
        S((w, 0.008, 0.025), (TRAY_X, y - 0.021, z), "steel"); z += 0.25
    hang = [((hx, TRAY_Z), "x") for hx in (-1.0, 0.0, 1.0)] + [((TRAY_X, hz), "z") for hz in (-0.2, 0.8)]
    for (hx, hz), along in hang:
        for sgn in (-1, 1):
            p = (hx, hz + sgn * (w / 2 + 0.02)) if along == "x" else (hx + sgn * (w / 2 + 0.02), hz)
            vis.seg(g, n, (p[0], y - 0.035, p[1]), (p[0], CEIL, p[1]), 0.005, "steel")
        S((0.04, 0.02, w + 0.08) if along == "x" else (w + 0.08, 0.02, 0.04), (hx, y - 0.035, hz), "steel")
    # cables from the cabinet top glands into the tray
    c = CAB
    gx = PLATE + 0.15

    def up(xg, zg, lane, r):
        return [(xg, c["y1"], zg), (xg, c["y1"] + 0.1, zg), (xg + 0.03, _lay(r) - 0.03, TRAY_Z + LANES[lane]), (xg + 0.09, _lay(r), TRAY_Z + LANES[lane])]
    # motor power: tray to the drop over the motor terminal box (gland on its +x side)
    tb = (G.ROTOR[0] + 0.2, G.ROTOR[1] + 0.12, G.MOTOR_Z)
    r = 0.012; xl = TRAY_X - LANES["motor"]
    pts = up(gx, -1.26, "motor", r) + _tray_path("motor", r, gx + 0.15, to_z=tb[2])[1:]
    pts += [(xl, MR + 0.95, tb[2]), (xl - 0.03, tb[1] + 0.04, tb[2]), (tb[0] + 0.07 + 0.012, tb[1], tb[2])]
    _cable(vis, g, n, pts, r, "c_black", glands=(0, 1))
    # brake magnet: drop onto its top
    r = 0.006; xl = TRAY_X - LANES["brake"]
    mag = (G.ROTOR[0], G.ROTOR[1] + 0.3, G.DRUM_Z)
    pts = up(PLATE + 0.08, -1.215, "brake", r) + _tray_path("brake", r, PLATE + 0.25, to_z=mag[2])[1:]
    pts += [(xl, MR + 1.35, mag[2]), (mag[0] + 0.05, MR + 1.15, mag[2]), (mag[0] + 0.05, mag[1] + 0.07, mag[2])]
    _cable(vis, g, n, pts, r, "c_gray", glands=(0, 1))
    # encoder on the motor's back end
    r = 0.004; xl = TRAY_X - LANES["enc"]
    enc = (G.ROTOR[0], G.ROTOR[1] + 0.082, G.MOTOR_Z + 0.29)
    pts = up(PLATE + 0.1, -1.15, "enc", r) + _tray_path("enc", r, PLATE + 0.27, to_z=1.1)[1:]
    pts += [(xl, MR + 1.2, 1.2), (enc[0] + 0.06, MR + 0.86, enc[2] + 0.03), (enc[0], enc[1] + 0.005, enc[2])]
    _cable(vis, g, n, pts, r, "c_green", glands=(0,))
    # terminal box on the motor: walls, lid that opens, six studs with the delta links, phase leads from the gland
    box = Box(plant, vis, g, "bornera_motor", "Bornera del motor", tb, (0.14, 0.1, 0.16), "motor", (1, 1), (2, -1), open_deg=110, t=0.006)
    for k, zz in enumerate((-0.04, 0.0, 0.04)):
        for xx in (-0.03, 0.03):
            vis.cyl(g, n, 0.007, 0.03, (tb[0] + xx, tb[1] - 0.02, tb[2] + zz), "y", "bronze")
        S((0.075, 0.004, 0.014), (tb[0], tb[1] - 0.004, tb[2] + zz), "bronze")
    vis.cyl(g, n, 0.019, 0.02, (tb[0] + 0.077, tb[1], tb[2]), "x", "dark")
    for zz, col in ((-0.04, "c_brown"), (0.0, "c_black"), (0.04, "c_gray")):
        vis.run(g, n, [(tb[0] + 0.065, tb[1], tb[2]), (tb[0] + 0.045, tb[1] + 0.005, tb[2] + zz), (tb[0] + 0.03, tb[1] - 0.003, tb[2] + zz)], 0.004, col)
    vis.cyl(g, n, 0.012, 0.015, (mag[0] + 0.05, mag[1] + 0.077, mag[2]), "y", "dark")             # brake magnet gland
    # kit base unit on the back wall: box with a front cover that opens, board, radio, backup battery, antenna
    bx, by, bz = BASE
    base = Box(plant, vis, g, "base_kit", "Base madre del kit", BASE, BASE_S, "kit", (2, 1), (1, 1), open_deg=100, t=0.005, tag="kit_base")
    base.on_lid((0.18, 0.04, 0.003), (bx, by + 0.05, bz + BASE_S[2] / 2 + 0.0065), "white")
    base.on_lid((0.008, 0.008, 0.003), (bx + 0.1, by + 0.05, bz + BASE_S[2] / 2 + 0.0065), "light")
    zb = bz - BASE_S[2] / 2
    S((0.26, 0.18, 0.003), (bx, by, zb + 0.008), "pcb")
    S((0.05, 0.04, 0.012), (bx + 0.07, by + 0.04, zb + 0.016), "steel")
    S((0.09, 0.05, 0.035), (bx - 0.07, by - 0.04, zb + 0.027), "dark")
    S((0.04, 0.04, 0.006), (bx + 0.0, by - 0.02, zb + 0.013), "chip")
    S((0.12, 0.014, 0.018), (bx - 0.02, by + 0.07, zb + 0.018), "c_green")
    for k in range(4):
        S((0.006, 0.006, 0.004), (bx + 0.06 + k * 0.012, by - 0.06, zb + 0.012), "light" if k else "red")
    top = by + BASE_S[1] / 2
    ant = (bx + 0.11, top, bz - 0.02)
    vis.cyl(g, n, 0.006, 0.18, (ant[0], top + 0.09, ant[2]), "y", "dark", "kit_base_ant")
    vis.cyl(g, n, 0.012, 0.02, (ant[0], top + 0.01, ant[2]), "y", "dark")
    for lane, xb, r, col in (("kit", bx - 0.08, 0.004, "c_kit"), ("clamp", bx - 0.02, 0.0025, "c_kit")):
        zg = c["z1"] - (0.08 if lane == "kit" else 0.13)
        pts = [(gx - 0.02, c["y1"], zg), (gx - 0.02, c["y1"] + 0.18, zg), (gx + 0.06, _lay(r) - 0.02, TRAY_Z + LANES[lane] + 0.04),
               (gx + 0.12, _lay(r), TRAY_Z + LANES[lane]), (xb, _lay(r), TRAY_Z + LANES[lane]), (xb, _lay(r) - 0.12, bz - 0.01),
               (xb, top + 0.002, bz - 0.01)]
        _cable(vis, g, n, pts, r, col, glands=(0, 1))
    # main switch on the left wall: supply conduit from the ceiling, outgoing cable down into the floor trunking
    ms = (X0 + 0.05, MR + 1.4, 0.15)
    S((0.1, 0.24, 0.18), ms, "cabinet")
    S((0.004, 0.09, 0.09), (ms[0] + 0.052, ms[1] + 0.02, ms[2]), "white")
    vis.cyl(g, n, 0.025, 0.02, (ms[0] + 0.062, ms[1] + 0.02, ms[2]), "x", "red")
    S((0.02, 0.07, 0.016), (ms[0] + 0.075, ms[1] + 0.02, ms[2]), "red")
    vis.seg(g, n, (X0 + 0.04, CEIL, ms[2]), (X0 + 0.04, ms[1] + 0.12, ms[2]), 0.012, "c_gray")
    vis.seg(g, n, (X0 + 0.04, ms[1] - 0.12, ms[2]), (X0 + 0.04, MR + 0.06, ms[2]), 0.01, "c_black")
    # floor trunking along the left wall into the cabinet plinth; governor switch cable into it
    S((0.08, 0.06, 0.8 - c["z1"]), (X0 + 0.04, MR + 0.03, (0.8 + c["z1"]) / 2), "duct")
    gs = (G.GOV[0] + 0.2, MR + 0.24, G.GOV[2] - 0.12)
    _cable(vis, g, n, [(gs[0], gs[1], gs[2] - 0.02), (gs[0], MR + 0.06, gs[2] - 0.1), (gs[0], MR + 0.006, 0.35), (X0 + 0.085, MR + 0.006, 0.35)], 0.005, "c_gray", glands=(0,))
    # hoistway riser comes up through the slab and runs into the plinth
    S((0.12, 0.02, 0.14), (G.HX0 + 0.05, MR + 0.01, -0.4), "dark")
    for dz, r, col in ((-0.02, 0.01, "c_gray"), (0.025, 0.008, "c_black")):
        pts = [(G.HX0 + 0.05, MR - 0.02, -0.4 + dz), (G.HX0 + 0.05, MR + 0.04, -0.42 + dz), (G.HX0 - 0.08, MR + r, -0.5 + dz),
               (c["x1"] + 0.02, MR + r, -0.66 + dz), (c["x1"] - 0.04, MR + 0.05, -0.68 + dz)]
        vis.run(g, n, pts, r, col)


# ---------------- hoistway: riser duct, travel-cable box, landing locks, door-zone vanes, limits, pit ----------------
def _hoistway(vis, plant):
    g, n = plant.ground, "ground"
    S = lambda size, pos, c, tag=None: vis.box(g, n, size, pos, c, tag)
    xr, zr = G.HX0 + 0.03, -0.4
    y_lo, y_hi = G.PIT + 0.3, MR - 0.3
    S((0.06, y_hi - y_lo, 0.1), (xr, (y_lo + y_hi) / 2, zr), "duct")
    for k in range(int((y_hi - y_lo) / 1.0)):
        S((0.064, 0.02, 0.104), (xr, y_lo + 0.5 + k, zr), "steel")          # duct clips
    # mid-hoistway junction box where the travel cable is fixed
    tf = G.TRAVEL_FIX
    jb = (G.HX0 + 0.11, tf[1] + 0.16, zr)
    box = Box(plant, vis, g, "caja_viajero", "Caja del cable viajero", jb, (0.1, 0.28, 0.22), "cabinet", (0, 1), (2, -1), open_deg=100, t=0.004)
    box.on_lid((0.003, 0.05, 0.1), (jb[0] + 0.053, jb[1] + 0.08, zr), "white")
    for k in range(10):
        S((0.03, 0.05, 0.008), (jb[0] - 0.03, jb[1] + 0.02, zr - 0.06 + k * 0.013), "terminal")
    S((0.006, 0.035, 0.18), (jb[0] - 0.047, jb[1] + 0.02, zr), "steel")
    S((0.04, 0.03, 0.04), (tf[0], tf[1] - 0.005, tf[2]), "dark")           # travel cable clamp under the box
    vis.seg(g, n, (tf[0], tf[1] + 0.01, tf[2]), (jb[0] - 0.02, jb[1] - 0.04, zr), 0.012, "c_black")
    # landing door interlocks: box on each header, cable along the front and left walls into the riser
    for f in range(G.FLOORS):
        y = f * G.FH
        il = (-0.33, y + 2.28, G.LANDING_Z - 0.05)
        S((0.12, 0.1, 0.04), il, "dark")
        S((0.03, 0.03, 0.02), (il[0] + 0.07, il[1] - 0.04, il[2] - 0.005), "red")
        yy = y + 2.36
        pts = [(il[0] - 0.06, il[1] + 0.02, il[2]), (il[0] - 0.08, yy, G.HZ1 - 0.02), (G.HX0 + 0.015, yy, G.HZ1 - 0.02),
               (G.HX0 + 0.015, yy, zr + 0.05), (xr, yy, zr + 0.05)]
        vis.run(g, n, pts, 0.004, "c_gray")
        # door-zone vane on the left wall, read by the magnetic sensor on the car
        S((0.11, 0.24, 0.004), (G.HX0 + 0.055, y + 2.6, -0.05), "dark")
        S((0.02, 0.24, 0.03), (G.HX0 + 0.01, y + 2.6, -0.05), "steel")
    # final limit switches (top and bottom) on the left wall, tripped by the cam on the car
    for yl in ((G.FLOORS - 1) * G.FH + 1.95, 1.25):
        S((0.05, 0.1, 0.06), (G.HX0 + 0.04, yl, 0.35), "dark")
        S((0.05, 0.012, 0.012), (G.HX0 + 0.085, yl, 0.35), "steel")
        vis.cyl(g, n, 0.015, 0.012, (G.HX0 + 0.11, yl, 0.35), "z", "rubber")
        vis.run(g, n, [(G.HX0 + 0.02, yl - 0.05, 0.32), (G.HX0 + 0.015, yl - 0.1, 0.2), (G.HX0 + 0.015, yl - 0.1, zr + 0.05), (xr, yl - 0.1, zr + 0.05)], 0.004, "c_gray")
    # pit: cable from the riser around the walls to the stop switch, light and the socket of the kit pit module
    yp = G.PIT + 1.35
    zb, xw = G.HZ0 + 0.015, G.HX1 - 0.015
    pts = [(xr, yp, zr - 0.05), (G.HX0 + 0.015, yp, zr - 0.08), (G.HX0 + 0.015, yp, zb), (xw, yp, zb), (xw, yp, G.HZ1 - 0.12),
           (G.HX1 - 0.1, G.PIT + 1.12, G.HZ1 - 0.1)]
    vis.run(g, n, pts, 0.005, "c_gray")
    vis.run(g, n, [(G.HX1 - 0.25, yp, zb), (G.HX1 - 0.25, G.PIT + 1.56, zb)], 0.004, "c_gray")
    sock = (G.HX1 - 0.025, G.PIT + 0.7, -0.7)
    vis.run(g, n, [(xw, yp, -0.7), (xw, sock[1] + 0.06, -0.7)], 0.004, "c_gray")
    S((0.05, 0.1, 0.1), sock, "white")
    S((0.03, 0.04, 0.04), (sock[0] - 0.035, sock[1] - 0.01, sock[2]), "dark")                         # plug
    pk = (G.HX1 - 0.35, G.PIT + 0.05, G.CW_Z + 0.05)
    box = Box(plant, vis, g, "kit_foso", "Módulo del foso (kit)", pk, (0.2, 0.1, 0.14), "kit", (1, 1), (2, -1), open_deg=105, t=0.005, tag="kit_pit")
    S((0.16, 0.003, 0.1), (pk[0], pk[1] - 0.04, pk[2]), "pcb")
    S((0.03, 0.006, 0.03), (pk[0] + 0.04, pk[1] - 0.036, pk[2]), "chip")
    S((0.06, 0.03, 0.05), (pk[0] - 0.04, pk[1] - 0.02, pk[2] + 0.02), "dark")
    vis.cyl(g, n, 0.006, 0.14, (pk[0] + 0.07, pk[1] + 0.12, pk[2] + 0.05), "y", "dark")
    _cable(vis, g, n, [(sock[0] - 0.055, sock[1] - 0.01, sock[2]), (sock[0] - 0.1, sock[1] - 0.25, sock[2] - 0.05),
                       (pk[0] + 0.2, G.PIT + 0.08, pk[2]), (pk[0] + 0.1, pk[1], pk[2])], 0.004, "c_black", glands=(1,))


# ---------------- car: car-top box, AT40, roof duct, light curtain, door contact, door-zone sensor, kit ----------------
def _car(vis, plant, y0):
    car, n = plant.car, "car"
    Y = lambda p: (p[0], p[1] + y0, p[2])
    S = lambda size, pos, c, tag=None: vis.box(car, n, size, Y(pos), c, tag)
    R = lambda pts, r, col, tag=None: vis.run(car, n, [Y(p) for p in pts], r, col, tag)
    x0, x1 = G.CAR_X - G.CAR_W / 2, G.CAR_X + G.CAR_W / 2
    z0, z1 = G.CAR_FRONT - G.CAR_D, G.CAR_FRONT
    roof = G.CAB_H + 0.1
    # car-top inspection box: stop, up/down/common buttons and the normal/inspection switch on top;
    # front cover opens onto the terminal strip, where the kit's door clamp sits on the AT40 supply L wire
    jb = (x1 - 0.3, roof + 0.075, z0 + 0.2)
    js = (0.25, 0.15, 0.12)
    box = Box(plant, vis, car, "caja_techo", "Caja de inspección (techo de cabina)", Y(jb), js, "cabinet", (2, 1), (1, -1), open_deg=95, t=0.004, tag="car_jb")
    top = jb[1] + js[1] / 2
    vis.cyl(car, n, 0.02, 0.025, Y((jb[0] - 0.08, top + 0.012, jb[2])), "y", "red")
    for k, col in enumerate(("dark", "c_blue", "dark")):
        vis.cyl(car, n, 0.012, 0.015, Y((jb[0] - 0.02 + k * 0.035, top + 0.008, jb[2] + 0.015)), "y", col)
    S((0.03, 0.02, 0.03), (jb[0] + 0.09, top + 0.01, jb[2] - 0.02), "dark")
    S((0.006, 0.006, 0.025), (jb[0] + 0.09, top + 0.023, jb[2] - 0.02), "white")
    zin = jb[2] - js[2] / 2 + 0.01
    S((0.2, 0.008, 0.035), (jb[0], jb[1] - 0.02, zin + 0.004), "steel")
    for k in range(12):
        S((0.009, 0.05, 0.04), (jb[0] - 0.09 + k * 0.0105, jb[1] - 0.02, zin + 0.025), "c_blue" if k in (1, 4) else ("c_ye" if k == 2 else "terminal"))
    # AT40 supply L wire from its terminal to the -x side gland, with the kit's split-core clamp on it
    lt = (jb[0] - 0.09, jb[1] - 0.045, zin + 0.03)
    R([lt, (jb[0] - 0.09, jb[1] - 0.06, zin + 0.05), (jb[0] - js[0] / 2 + 0.01, jb[1] - 0.05, jb[2] + 0.01)], 0.003, "c_brown")
    cc = (jb[0] - 0.1, jb[1] - 0.058, zin + 0.05)
    for (sx, sz, px, pz) in ((0.03, 0.008, 0, -0.012), (0.03, 0.008, 0, 0.012), (0.008, 0.016, -0.012, 0), (0.008, 0.016, 0.012, 0)):
        S((sx, 0.018, sz), (cc[0] + px, cc[1], cc[2] + pz), "kit", "kit_clamp_door" if pz == -0.012 else None)
    # roof cable duct (L shape) and the cables between the box, the AT40 and the door equipment
    yd = roof + 0.02
    S((1.35, 0.04, 0.05), (0.13, yd, 0.45), "duct")
    S((0.05, 0.04, 0.74), (0.8, yd, 0.06), "duct")
    xs = jb[0] - js[0] / 2
    for k, (zz, yy, r, col) in enumerate(((-0.39, 0.035, 0.005, "c_gray"), (-0.35, 0.035, 0.004, "c_gray"), (-0.31, 0.04, 0.0045, "c_kit"))):
        if col == "c_kit":
            continue
        pts = [(xs, jb[1] - yy + 0.02, jb[2] + zz + 0.35), (0.85, roof + r, -0.3), (0.81, yd, -0.29)]
        _cable(vis, car, n, [Y(p) for p in pts], r, col, glands=(0,))
    # AT40 door controller (relay version, 320 x 60 x 80 mm) on its bracket behind the header; lid opens upward
    at = (G.CAR_X - 0.1, 2.7, z1 - 0.12)
    ab = Box(plant, vis, car, "at40", "SIDOOR AT40", Y(at), (0.32, 0.06, 0.08), "at40", (1, 1), (2, -1), open_deg=110, t=0.004, tag="at40")
    ab.on_lid((0.12, 0.002, 0.04), Y((at[0] - 0.06, at[1] + 0.033, at[2])), "white")
    S((0.3, 0.003, 0.07), (at[0], at[1] - 0.026, at[2]), "pcb")
    for k in range(5):
        S((0.03, 0.012, 0.012), (at[0] - 0.12 + k * 0.05, at[1] - 0.018, at[2] - 0.028), "c_green")
    S((0.04, 0.02, 0.03), (at[0] + 0.08, at[1] - 0.012, at[2] + 0.01), "chip")
    S((0.3, 0.02, 0.012), (at[0], at[1] - 0.04, at[2] + 0.034), "dark")                              # bracket
    S((0.3, 0.13, 0.006), (at[0], at[1] - 0.11, at[2] + 0.04), "dark")
    ab_back = at[2] - 0.04
    for xx, r, col in ((at[0] - 0.1, 0.005, "c_gray"), (at[0] - 0.04, 0.004, "c_gray")):
        pts = [(xx, at[1], ab_back), (xx, at[1] - 0.01, ab_back - 0.04), (xx, roof + 0.12, 0.5), (xx, yd + 0.01, 0.47)]
        _cable(vis, car, n, [Y(p) for p in pts], r, col, glands=(0,))
    # M3 motor cable (AT40 -> motor), its connector on the motor
    m3 = (G.PULLEY[0], 2.72, G.DOOR_Z - 0.06 - 0.118 - 0.0755)
    pts = [(at[0] + 0.12, at[1], ab_back), (at[0] + 0.14, at[1] + 0.03, ab_back - 0.04), (m3[0] - 0.1, m3[1] + 0.05, m3[2] - 0.04), (m3[0], m3[1], m3[2] - 0.02), (m3[0], m3[1], m3[2])]
    _cable(vis, car, n, [Y(p) for p in pts], 0.004, "c_black", glands=(0, 1))
    # light curtain strips on both entrance jambs, cables up through the roof edge to the AT40
    for xx in (-0.41, 0.41):
        S((0.02, 1.8, 0.015), (xx, 1.0, z1 + 0.015), "dark")
        S((0.008, 1.76, 0.002), (xx - math.copysign(0.011, xx), 1.0, z1 + 0.015), "red")
        pts = [(xx, 1.9, z1 + 0.015), (xx, roof + 0.01, z1 + 0.015), (xx, roof + 0.004, z1 - 0.06), (xx, yd + 0.005, 0.47)]
        R(pts, 0.0028, "c_black")
    R([(0.0, yd + 0.02, 0.45), (at[0] + 0.02, roof + 0.12, 0.52), (at[0] + 0.02, at[1] - 0.005, ab_back - 0.03), (at[0] + 0.02, at[1], ab_back)], 0.0035, "c_black")
    # car door contact on the header at the closed position, cable into the roof duct
    S((0.05, 0.04, 0.04), (-0.47, 2.42, z1 + 0.025), "dark")
    S((0.012, 0.03, 0.01), (-0.435, 2.4, z1 + 0.04), "steel")
    R([(-0.47, 2.44, z1 + 0.005), (-0.47, 2.44, z1 - 0.1), (-0.55, yd + 0.01, 0.47), (-0.63, yd, 0.45)], 0.003, "c_gray")
    # door-zone sensor (U-shaped, straddles the wall vanes) on a bracket from the left stile, final-limit cam
    xst = x0 - 0.1
    S((xst - (G.HX0 + 0.1), 0.03, 0.02), ((xst + G.HX0 + 0.1) / 2, 2.6, -0.05), "paint")
    S((0.04, 0.08, 0.008), (G.HX0 + 0.08, 2.6, -0.05 - 0.016), "dark"); S((0.04, 0.08, 0.008), (G.HX0 + 0.08, 2.6, -0.05 + 0.016), "dark")
    S((0.02, 0.08, 0.04), (G.HX0 + 0.11, 2.6, -0.05), "dark")
    R([(G.HX0 + 0.12, 2.62, -0.05), (xst - 0.05, 2.6, -0.02), (xst + 0.04, 2.45, 0.2), (xst + 0.08, roof + 0.01, 0.4), (-0.63, yd, 0.45)], 0.003, "c_gray")
    S((xst - (G.HX0 + 0.12), 0.03, 0.02), ((xst + G.HX0 + 0.12) / 2, 1.6, 0.35), "paint")
    S((0.012, 0.65, 0.03), (G.HX0 + 0.135, 1.6, 0.35), "steel")
    # travel cable: from the hook under the platform, up behind the back wall, over the roof into the box
    hook = (x0 + 0.2, -0.38, z0 + 0.15)
    pts = [(hook[0], hook[1] + 0.05, hook[2] - 0.03), (hook[0], -0.2, z0 - 0.06), (hook[0], roof + 0.01, z0 - 0.06),
           (hook[0] + 0.05, roof + 0.012, z0 + 0.1), (xs - 0.1, roof + 0.012, jb[2] - 0.04), (xs, jb[1] - 0.04, jb[2] - 0.04)]
    _cable(vis, car, n, [Y(p) for p in pts], 0.011, "c_black", glands=(-1,))
    # kit car module on the roof: box whose lid opens, antenna; fed from the car-top box (lighting
    # circuit), clamp lead from the box, accelerometer puck on the crosshead
    km = (0.05, roof + 0.04, -0.15)
    kb = Box(plant, vis, car, "kit_cabina", "Módulo de cabina (kit)", Y(km), (0.16, 0.08, 0.12), "kit", (1, 1), (2, -1), open_deg=105, t=0.004, tag="kit_car")
    kb.on_lid((0.08, 0.002, 0.03), Y((km[0], km[1] + 0.043, km[2] + 0.02)), "white")
    S((0.14, 0.003, 0.1), (km[0], km[1] - 0.03, km[2]), "pcb")
    S((0.02, 0.006, 0.02), (km[0] - 0.03, km[1] - 0.026, km[2] + 0.02), "chip")
    S((0.05, 0.025, 0.04), (km[0] + 0.035, km[1] - 0.016, km[2] - 0.02), "steel")
    vis.cyl(car, n, 0.006, 0.16, Y((km[0] - 0.06, km[1] + 0.12, km[2] - 0.045)), "y", "dark")
    for zz, r in ((-0.012, 0.0045), (0.012, 0.0025)):
        pts = [(xs, jb[1] - 0.035, jb[2] + zz + 0.04), (xs - 0.1, roof + r, jb[2] + zz + 0.05), (km[0] + 0.25, roof + r, km[2] + zz),
               (km[0] + 0.08, km[1] - 0.015, km[2] + zz)]
        _cable(vis, car, n, [Y(p) for p in pts], r, "c_kit", glands=(0, -1))
    puck = (-0.2, 3.08, G.CAR_Z)
    vis.cyl(car, n, 0.022, 0.025, Y((puck[0], puck[1] + 0.0125, puck[2])), "y", "kit", "kit_acc_car")
    pts = [(puck[0] + 0.02, puck[1] + 0.012, puck[2]), (puck[0] + 0.04, puck[1], G.CAR_Z + 0.09), (xst + 0.06, 2.95, G.CAR_Z + 0.09),
           (xst + 0.06, roof + 0.01, G.CAR_Z + 0.05), (km[0] - 0.12, roof + 0.004, km[2]), (km[0] - 0.08, km[1] - 0.015, km[2])]
    _cable(vis, car, n, [Y(p) for p in pts], 0.0025, "c_kit", glands=(-1,))


# ---------------- counterweight: kit module on battery ----------------
def _counterweight(vis, plant):
    cw = plant.cw
    p = cw.GetPos()
    h = G.CW_H
    c = (p.x + 0.27, p.y + h / 2 + 0.19, p.z)
    b = Box(plant, vis, cw, "kit_contrapeso", "Módulo de contrapeso (kit)", c, (0.14, 0.08, 0.1), "kit", (1, 1), (2, -1), open_deg=105, t=0.004, tag="kit_cw")
    vis.box(cw, "cw", (0.06, 0.04, 0.06), (c[0] - 0.02, c[1] - 0.02, c[2]), "dark")       # battery
    vis.box(cw, "cw", (0.12, 0.003, 0.08), (c[0], c[1] - 0.036, c[2]), "pcb")
    vis.cyl(cw, "cw", 0.005, 0.1, (c[0] + 0.05, c[1] + 0.09, c[2] + 0.03), "y", "dark")
