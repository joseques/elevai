"""Ropes and cables drawn as real tubes in the Chrono window.

The hoist ropes, the governor rope and the travelling cable are drawn as one mutable triangle mesh on
the ground body: every rope is a round tube that follows its true path (straight runs plus the arc it
wraps on each sheave), and the vertices are moved every frame from the car and counterweight
positions Chrono computed. They carry no force: the rope forces are in plant_elevator.
"""
import math
import numpy as np
import pychrono as chrono
from . import geometry as GEO
from . import detail_hw

V = chrono.ChVector3d

N_HOIST = 4                    # hoist ropes, 10 mm, side by side in the sheave grooves
HOIST_R = 0.005
HOIST_GAP = 0.030
GOV_ROPE_R = 0.004
TRAV_R = 0.012                 # travelling cable (drawn round)
SIDES = 10


def _arc(c, r, a0, a1, n, z):
    """Points on a circle in the x-y plane from angle a0 to a1 (radians)."""
    return [(c[0] + r * math.cos(a), c[1] + r * math.sin(a), z) for a in np.linspace(a0, a1, n)]


def _ext_tangent_cw(c1, r1, c2, r2):
    """Angle of the normal of the tangent that leaves circle 1 and reaches circle 2, both wrapped clockwise."""
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    L, phi = math.hypot(dx, dy), math.atan2(dy, dx)
    b = math.acos((r1 - r2) / L)
    for a in (phi + b, phi - b):
        d = (math.sin(a), -math.cos(a))           # clockwise travel direction for normal a
        if d[0] * dx + d[1] * dy > 0:
            return a
    return phi + b


class Ropes:
    def __init__(self, plant, color_hoist=(0.32, 0.33, 0.35), color_gov=(0.62, 0.50, 0.16), color_trav=(0.08, 0.08, 0.09)):
        self.p = plant
        S, D = GEO.SHEAVE, GEO.DEFL
        # sheave and deflector turn about x: work in the (u, y) plane with u = -z (car side = small u)
        self.S2, self.D2 = (-S[2], S[1]), (-D[2], D[1])
        self.alpha = _ext_tangent_cw(self.S2, GEO.SHEAVE_R, self.D2, GEO.DEFL_R)
        # travelling cable: from the hook under the car platform (geometry: "travel_hook") down in a U loop
        # and up to its fixed end in the junction box on the left hoistway wall at mid travel, where the
        # cable from the controller comes down the wall (geometry.TRAVEL_FIX and its box, wiring.py)
        x0, z0 = GEO.CAR_X - GEO.CAR_W / 2, GEO.CAR_FRONT - GEO.CAR_D
        self.trav_car = (x0 + 0.2, -0.43, z0 + 0.15)                          # car-local, bottom of the hook
        fix = getattr(GEO, "TRAVEL_FIX", None)
        if fix is None:      # older geometry without the junction box: same point, with a box drawn here
            fix = (GEO.HX0 + 0.11, (GEO.TOP + GEO.PIT) / 2 - 0.03, -0.4)
            box = chrono.ChVisualShapeBox(0.12, 0.3, 0.25); box.SetColor(chrono.ChColor(0.55, 0.57, 0.6))
            plant.ground.AddVisualShape(box, chrono.ChFramed(V(GEO.HX0 + 0.06, fix[1] + 0.12, fix[2]), chrono.QUNIT))
        self.trav_fix = tuple(fix)
        r_loop = math.hypot(self.trav_fix[0] - self.trav_car[0], self.trav_fix[2] - self.trav_car[2]) / 2
        self.trav_len = self.trav_fix[1] + self.trav_car[1] - 2 * (GEO.PIT + 0.35 + r_loop) + math.pi * r_loop
        self.paths = []                                # (colour index, radius) per path
        self.groups = [(color_hoist, [HOIST_R] * N_HOIST), (color_gov, [GOV_ROPE_R]), (color_trav, [TRAV_R])]
        self.meshes = []
        for col, radii in self.groups:
            m = chrono.ChTriangleMeshConnected()
            sh = chrono.ChVisualShapeTriangleMesh(); sh.SetMesh(m); sh.SetMutable(True)
            sh.SetColor(chrono.ChColor(*col))
            mat = sh.GetMaterial(0) if sh.GetNumMaterials() else None
            if mat is not None:
                mat.SetMetallic(0.6); mat.SetRoughness(0.45)
            plant.ground.AddVisualShape(sh)
            self.meshes.append((m, radii))
        self._built = False
        self._prev = [None] * len(self.meshes)
        self.update()

    # ---------------- paths ----------------
    def _hoist(self, off, yc, yw):
        S2, D2, R, r = self.S2, self.D2, GEO.SHEAVE_R, GEO.DEFL_R
        a = self.alpha
        uy = [(S2[0] - R, yc + GEO.CAR_HITCH[1] + detail_hw.SOCKET_TOP, 0)]     # rope enters its wedge socket
        uy += _arc(S2, R, math.pi, a, 28, 0)
        uy += _arc(D2, r, a, 0.0, 14, 0)
        uy += [(D2[0] + r, yw + GEO.CW_HITCH[1] + detail_hw.CW_SOCKET_TOP, 0)]
        x = GEO.SHEAVE[0] + off
        return [(x, y, -u) for u, y, _ in uy]

    def _gov(self, yc):
        G, P, r = GEO.GOV, GEO.GOV_PIT, GEO.GOV_R
        z = G[2]
        arm = (G[0] - r, yc + GEO.GOV_ARM[1], z)
        pts = [arm]
        pts += _arc(G, r, math.pi, 0.0, 18, z)
        pts += _arc(P, r, 0.0, -math.pi, 18, z)
        pts += [arm]
        return pts

    def _trav(self, yc):
        F = self.trav_fix
        B = (self.trav_car[0], yc + self.trav_car[1], self.trav_car[2])
        rl = math.hypot(F[0] - B[0], F[2] - B[2]) / 2
        xc, zc = (F[0] + B[0]) / 2, (F[2] + B[2]) / 2
        yb = (F[1] + B[1] + math.pi * rl - self.trav_len) / 2
        yb = min(yb, F[1] - 0.05, B[1] - 0.05)
        pts = [F]
        for t in np.linspace(0, math.pi, 16):
            c = math.cos(t)
            pts.append((xc + (F[0] - xc) * c, yb - rl * math.sin(t), zc + (F[2] - zc) * c))
        pts.append(B)
        return pts

    # ---------------- tube mesh ----------------
    @staticmethod
    def _tube(pts, r):
        P = np.asarray(pts, float)
        n = len(P)
        T = np.zeros_like(P)
        T[1:-1] = P[2:] - P[:-2]; T[0] = P[1] - P[0]; T[-1] = P[-1] - P[-2]
        T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
        ref = np.eye(3)[int(np.argmin(np.abs(T).sum(axis=0)))]     # axis the path runs least along
        N1 = np.cross(T, ref)
        bad = np.linalg.norm(N1, axis=1) < 1e-3
        N1[bad] = np.cross(T[bad], np.roll(ref, 1))
        N1 /= np.linalg.norm(N1, axis=1, keepdims=True)
        N2 = np.cross(T, N1)
        ang = np.linspace(0, 2 * math.pi, SIDES, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        nrm = ca[None, :, None] * N1[:, None, :] + sa[None, :, None] * N2[:, None, :]
        ver = P[:, None, :] + r * nrm
        return ver.reshape(-1, 3), nrm.reshape(-1, 3), n

    def update(self):
        yc, yw = self.p.car.GetPos().y, self.p.cw.GetPos().y
        offs = [(k - (N_HOIST - 1) / 2) * HOIST_GAP for k in range(N_HOIST)]
        paths = [[self._hoist(o, yc, yw) for o in offs], [self._gov(yc)], [self._trav(yc)]]
        for gi, ((m, radii), plist) in enumerate(zip(self.meshes, paths)):
            vs, ns, counts = [], [], []
            for pts, r in zip(plist, radii):
                v, nn, n = self._tube(pts, r)
                vs.append(v); ns.append(nn); counts.append(n)
            v = np.concatenate(vs); nn = np.concatenate(ns)
            if not self._built:
                self._build(m, v, nn, counts)
                self._prev[gi] = v
                continue
            prev = self._prev[gi]
            changed = np.nonzero(np.abs(v - prev).max(axis=1) > 1e-5)[0]
            if len(changed):
                cv, cn = m.GetCoordsVertices(), m.GetCoordsNormals()
                for i in changed:
                    cv[int(i)] = V(*v[i]); cn[int(i)] = V(*nn[i])
                self._prev[gi] = v
        self._built = True

    @staticmethod
    def _build(m, v, nn, counts):
        cv, cn = m.GetCoordsVertices(), m.GetCoordsNormals()
        iv, inn = m.GetIndicesVertices(), m.GetIndicesNormals()
        for a, b in zip(v, nn):
            cv.push_back(V(*a)); cn.push_back(V(*b))
        base = 0
        for n in counts:
            for i in range(n - 1):
                for k in range(SIDES):
                    a = base + i * SIDES + k
                    b = base + i * SIDES + (k + 1) % SIDES
                    c, d = a + SIDES, b + SIDES
                    for tri in ((a, b, d), (a, d, c)):
                        iv.push_back(chrono.ChVector3i(*tri)); inn.push_back(chrono.ChVector3i(*tri))
            base += n * SIDES
