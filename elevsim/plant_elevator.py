"""The whole elevator in one Project Chrono system, with every visible moving part as a Chrono body.

Bodies and how they are joined:
- car and counterweight: prismatic along y on their rails; elastic ropes (stiffness EA/L, L changes
  with the position) pull them towards the traction sheave.
- traction sheave: revolute; motor rotor (with the brake drum and fan): revolute on its own axis;
  the worm gear between them is a rigid ChShaftsGear (ratio 1/N) with the efficiency loss applied
  according to power flow.
- brake: two shoe bodies on prismatic joints, closed by a spring, opened by the magnet; the drum is
  held only while both shoes touch it.
- governor sheave (machine room) and tension pulley (pit): revolute, turned by the governor rope
  clamped to the car (rigid rope, ChShaftsGear between car travel and their rotation).
- deflector sheave: revolute, turned by the counterweight rope the same way.
- SIDOOR on the car: car door panel on a prismatic joint relative to the car, belt pulley on a
  revolute joint driven by the M3 motor torque, two hanger rollers that roll on the door rail.
- one landing door per floor on a prismatic joint, closed by its closer; the car door vane drags it
  open (stiff coupling) only while the car is in that floor's door zone.

Coordinates: elevsim.geometry. Positive sheave angle raises the car.
"""
import math
import pychrono as chrono
from . import geometry as GEO
from . import wiring
from . import damage

G = 9.81
V = chrono.ChVector3d


class ElevatorPlant:
    def __init__(self, hp, dp, rng, landings, faults=None, load_kg=0.0, start_floor=0, dt=1e-3, visuals=True):
        self.hp, self.dp, self.rng, self.dt, self.landings = hp, dp, rng, dt, landings
        self.f = {**dict(guide_wear=0.0, brake_drag=0.0, motor_bearing=0.0, rope_k_mult=1.0,
                         friction_mult=1.0, flat_spot_amp=0.0, roughness_mult=1.0, belt_k_mult=1.0,
                         backlash=0.0, misalign=0.0), **(faults or {})}
        v = lambda k: hp[k].value
        dpv = lambda k: dp[k].value
        self.R, self.N = v("sheave_radius"), v("gear_ratio")
        self.FH = v("floor_height")
        self.m_door_total = dpv("door_mass")
        self.m_cdoor, self.m_ldoor = 0.55 * self.m_door_total, 0.45 * self.m_door_total
        self.m_car = v("car_mass") + load_kg
        self.m_hung = self.m_car + self.m_cdoor + 1.0 + 0.4          # + car door, pulley, rollers riding on it
        self.m_cw = v("cw_mass")
        self.var_fric = 1.0 + 0.06 * rng.standard_normal()
        self.vis = GEO.Visuals() if visuals else None
        self.bodies = {}
        self.lids = {}          # box lids and the cabinet door: key -> body, motor, angles (only with visuals)

        s = self.sys = chrono.ChSystemNSC()
        s.SetGravitationalAcceleration(V(0, -G, 0))
        s.SetSolverType(chrono.ChSolver.Type_SPARSE_LU)       # direct solver: the shaft gears mix tiny and large inertias
        ground = self.ground = self._body("ground", 1.0, (0, 0, 0), fixed=True)
        vert = chrono.QuatFromAngleX(-math.pi / 2)            # prismatic axis (local z) along global y
        horiz = chrono.QuatFromAngleY(math.pi / 2)            # along global x
        about_x = chrono.QuatFromAngleY(math.pi / 2)          # revolute axis (local z) along global x
        about_mz = chrono.QuatFromAngleY(math.pi)             # revolute axis along global -z

        y0 = start_floor * self.FH
        self.car = self._body("car", self.m_car, (0, y0, 0))
        self._joint(chrono.ChLinkLockPrismatic(), self.car, ground, (0, y0, 0), vert)
        self.cw0 = GEO.CW_TOP_AT_FLOOR0 - GEO.CW_H / 2 - y0
        self.cw = self._body("cw", self.m_cw, (GEO.CW_X, self.cw0, GEO.CW_Z))
        self._joint(chrono.ChLinkLockPrismatic(), self.cw, ground, (GEO.CW_X, self.cw0, GEO.CW_Z), vert)

        # traction sheave (axis -x, so a positive angle lifts the car rope on its front side)
        about_mx = chrono.QuatFromAngleY(-math.pi / 2)
        self.sheave = self._body("sheave", 400.0, GEO.SHEAVE, inertia=v("sheave_inertia"))
        self.hoist = chrono.ChLinkMotorRotationTorque()
        self.hoist.Initialize(self.sheave, ground, chrono.ChFramed(V(*GEO.SHEAVE), about_mx))
        self.hoist_fn = chrono.ChFunctionSetpoint(); self.hoist.SetTorqueFunction(self.hoist_fn); s.Add(self.hoist)
        # motor rotor with brake drum, geared rigidly to the sheave
        self.rotor = self._body("rotor", 40.0, GEO.ROTOR, inertia=v("motor_inertia"))
        self.rotor_link = chrono.ChLinkMotorRotationTorque()
        self.rotor_link.Initialize(self.rotor, ground, chrono.ChFramed(V(*GEO.ROTOR)))      # worm shaft along z
        self.rotor_fn = chrono.ChFunctionSetpoint(); self.rotor_link.SetTorqueFunction(self.rotor_fn); s.Add(self.rotor_link)
        self._gear(self.rotor, V(0, 0, 1), self.sheave, V(-1, 0, 0), 1.0 / self.N)
        # brake shoes on both sides of the drum (they slide along x)
        self.shoes = []
        for name, sgn in (("shoe_a", 1), ("shoe_b", -1)):
            pos = (GEO.ROTOR[0] + sgn * (GEO.DRUM_R + 0.02), GEO.ROTOR[1], GEO.DRUM_Z)
            b = self._body(name, 20.0, pos)
            self._joint(chrono.ChLinkLockPrismatic(), b, ground, pos, horiz)
            self.shoes.append((b, sgn, pos[0], b.AddAccumulator()))
        self.brake_cmd, self.brake_on, self.brake_angle = True, True, 0.0
        # overspeed governor + tension pulley (turned by the car), deflector (turned by the counterweight)
        self.gov = self._body("gov", 8.0, GEO.GOV, inertia=0.08)
        self._joint(chrono.ChLinkLockRevolute(), self.gov, ground, GEO.GOV, about_mz)
        self._gear_translation(self.car, V(0, 1, 0), self.gov, V(0, 0, -1), 1.0 / GEO.GOV_R)
        self.gov_pit = self._body("gov_pit", 8.0, GEO.GOV_PIT, inertia=0.08)
        self._joint(chrono.ChLinkLockRevolute(), self.gov_pit, ground, GEO.GOV_PIT, about_mz)
        self._gear_translation(self.car, V(0, 1, 0), self.gov_pit, V(0, 0, -1), 1.0 / GEO.GOV_R)
        self.defl = self._body("defl", 30.0, GEO.DEFL, inertia=0.3)
        self._joint(chrono.ChLinkLockRevolute(), self.defl, ground, GEO.DEFL, about_x)
        self._gear_translation(self.cw, V(0, 1, 0), self.defl, V(1, 0, 0), 1.0 / GEO.DEFL_R)   # rope leaves on its back side

        # rope references at the start, pre-stretched by the static load
        self.yc_ref0, self.yw_ref0 = y0, self.cw0
        self.EA = v("rope_EA") * self.f["rope_k_mult"]
        self.pre_c = self.m_hung * G / self._k(self._Lc(y0))
        self.pre_w = self.m_cw * G / self._k(self._Lw(self.cw0))
        self.acc_car, self.acc_cw = self.car.AddAccumulator(), self.cw.AddAccumulator()
        self.acc_sh, self.acc_rot = self.sheave.AddAccumulator(), self.rotor.AddAccumulator()
        self.T_car = self.T_cw = 0.0

        # --- SIDOOR door equipment on the car ---------------------------------
        self.door = self._body("door", self.m_cdoor, (0, y0, 0))
        self._joint(chrono.ChLinkLockPrismatic(), self.door, self.car, (0, y0, 0), horiz)
        pp = (GEO.PULLEY[0], GEO.PULLEY[1] + y0, GEO.PULLEY[2])
        self.pulley = self._body("pulley", 1.0, pp, inertia=dpv("rotor_inertia"))
        self.dmotor = chrono.ChLinkMotorRotationTorque()
        self.dmotor.Initialize(self.pulley, self.car, chrono.ChFramed(V(*pp)))
        self.dmotor_fn = chrono.ChFunctionSetpoint(); self.dmotor.SetTorqueFunction(self.dmotor_fn); s.Add(self.dmotor)
        self.rollers = []
        for i, rp in enumerate(GEO.ROLLERS):
            p = (rp[0], rp[1] + y0, rp[2])
            r = self._body(f"roller{i}", 0.2, p, inertia=6e-5)
            self._joint(chrono.ChLinkLockRevolute(), r, self.door, p, about_mz)
            self._gear_translation(self.door, V(1, 0, 0), r, V(0, 0, -1), 1.0 / GEO.ROLLER_R)
            self.rollers.append(r)
        self.acc_door, self.acc_pul = self.door.AddAccumulator(), self.pulley.AddAccumulator()
        self.ext_force, self.belt_force = 0.0, 0.0
        # landing doors, one per floor
        self.ldoors = []
        for fl in range(len(landings)):
            p = (0.0, fl * self.FH, GEO.LANDING_Z)
            b = self._body(f"landing{fl}", self.m_ldoor, p)
            self._joint(chrono.ChLinkLockPrismatic(), b, ground, p, horiz)
            self.ldoors.append((b, b.AddAccumulator()))

        if self.vis:
            GEO.build_static(self.vis, ground)
            GEO.build_car(self.vis, self.car, y0)
            GEO.build_cw(self.vis, self.cw)
            GEO.build_door(self.vis, self.door, y0)
            GEO.build_rotor(self.vis, self.rotor)
            GEO.build_sheave(self.vis, self.sheave)
            GEO.build_wheel(self.vis, self.gov, "gov", GEO.GOV, GEO.GOV_R, 0.05, "z", 2, "gov")
            for k in (-1, 1):   # governor flyweights ride on the sheave
                self.vis.box(self.gov, "gov", (0.12, 0.04, 0.03), (GEO.GOV[0] + k * 0.07, GEO.GOV[1], GEO.GOV[2] + 0.04), "red")
            GEO.build_wheel(self.vis, self.gov_pit, "gov_pit", GEO.GOV_PIT, GEO.GOV_R, 0.05, "z", 2, "gov_pit")
            GEO.build_wheel(self.vis, self.defl, "defl", GEO.DEFL, GEO.DEFL_R, 0.16, "x", 2, "defl")
            GEO.build_wheel(self.vis, self.pulley, "pulley", pp, 0.05, 0.05, "z", 2, "pulley")
            for i, r in enumerate(self.rollers):
                p = r.GetPos()
                GEO.build_wheel(self.vis, r, f"roller{i}", (p.x, p.y, p.z), GEO.ROLLER_R, 0.03, "z", 1, f"roller{i}", "rubber")
            for name, sgn in (("shoe_a", 1), ("shoe_b", -1)):
                b = self.bodies[name]; p = b.GetPos()
                self.vis.box(b, name, (0.04, 0.22, 0.12), (p.x + sgn * 0.0, p.y, p.z), "rubber", name)
                self.vis.box(b, name, (0.012, 0.24, 0.08), (p.x + sgn * 0.026, p.y, p.z), "steel")   # shoe back, inside the CAD arm
            for fl, (b, _) in enumerate(self.ldoors):
                p = b.GetPos()
                self.vis.box(b, f"landing{fl}", (0.84, 2.12, 0.04), (0, p.y + 1.08, GEO.LANDING_Z), "landing", f"landing{fl}")
                self.vis.box(b, f"landing{fl}", (0.84, 0.1, 0.03), (0, p.y + 2.22, GEO.LANDING_Z), "steel")
            wiring.build(self.vis, self, y0)      # cables, cabinet, kit hookups, boxes that open
            damage.build(self.vis, self, self.f)  # visible wear and dirt on the faulty part

    # ---------------- boxes that open ----------------
    def add_lid(self, key, label, parent, hinge, axis, angle, mass=0.3):
        """A lid or cabinet door: its own body, hinged to its box on the parent body by a rotation
        motor about the hinge line (axis 'x', 'y' or 'z' through the global point hinge). angle is
        the open position, rad (its sign makes the lid swing outwards)."""
        b = self._body(f"lid_{key}", mass, hinge, inertia=1e-3 * max(mass, 0.3))
        rot = {"x": chrono.QuatFromAngleY(math.pi / 2), "y": chrono.QuatFromAngleX(-math.pi / 2), "z": chrono.QUNIT}[axis]
        m = chrono.ChLinkMotorRotationAngle()
        m.Initialize(b, parent, chrono.ChFramed(V(*hinge), rot))
        fn = chrono.ChFunctionSetpoint(); m.SetAngleFunction(fn); self.sys.Add(m)
        self.lids[key] = dict(body=b, motor=m, fn=fn, label=label, axis=axis, angle=angle, hinge=tuple(hinge),
                              parent=parent.GetName(), cur=0.0, target=0.0)
        return b

    def set_lid(self, key, open_=True):
        L = self.lids[key]; L["target"] = L["angle"] if open_ else 0.0

    def toggle_lid(self, key):
        L = self.lids[key]; self.set_lid(key, L["target"] == 0.0)

    def set_all_lids(self, open_=True):
        for k in self.lids:
            self.set_lid(k, open_)

    def lid_open_fraction(self, key):
        L = self.lids[key]; return L["cur"] / L["angle"]

    def _move_lids(self):
        t, step = self.sys.GetChTime(), 1.6 * self.dt          # about 1 s from closed to fully open
        for L in self.lids.values():
            d = L["target"] - L["cur"]
            if d:
                L["cur"] += max(-step, min(step, d))
            L["fn"].SetSetpoint(L["cur"], t)

    # ---------------- building blocks ----------------
    def _body(self, name, mass, pos, fixed=False, inertia=None):
        b = chrono.ChBody(); b.SetName(name); b.SetMass(mass); b.SetPos(V(*pos)); b.SetFixed(fixed)
        if inertia is not None:
            b.SetInertiaXX(V(inertia, inertia, inertia))
        self.sys.Add(b); self.bodies[name] = b
        return b

    def _joint(self, link, b1, b2, pos, rot):
        link.Initialize(b1, b2, chrono.ChFramed(V(*pos), rot)); self.sys.Add(link)
        return link

    def _gear(self, b1, d1, b2, d2, ratio):
        """Rigid gear between two body rotations: speed2 = ratio * speed1."""
        a, c = chrono.ChShaft(), chrono.ChShaft()
        for sh in (a, c):
            sh.SetInertia(1e-4); self.sys.Add(sh)
        ja = chrono.ChShaftBodyRotation(); ja.Initialize(a, b1, d1); self.sys.Add(ja)
        jc = chrono.ChShaftBodyRotation(); jc.Initialize(c, b2, d2); self.sys.Add(jc)
        g = chrono.ChShaftsGear(); g.Initialize(a, c); g.SetTransmissionRatio(ratio); self.sys.Add(g)

    def _gear_translation(self, b1, d1, b2, d2, ratio):
        """Rope or rolling contact without slip: rotation speed of b2 = ratio * translation speed of b1."""
        a, c = chrono.ChShaft(), chrono.ChShaft()
        for sh in (a, c):
            sh.SetInertia(1e-4); self.sys.Add(sh)
        ja = chrono.ChShaftBodyTranslation(); ja.Initialize(a, b1, d1, b1.GetPos()); self.sys.Add(ja)
        jc = chrono.ChShaftBodyRotation(); jc.Initialize(c, b2, d2); self.sys.Add(jc)
        g = chrono.ChShaftsGear(); g.Initialize(a, c); g.SetTransmissionRatio(ratio); self.sys.Add(g)

    # ---------------- rope geometry ----------------
    def _Lc(self, y): return max(GEO.SHEAVE[1] - (y + GEO.CAR_HITCH[1]), 1.0)
    def _Lw(self, y): return max(GEO.SHEAVE[1] - (y + GEO.CW_HITCH[1]), 1.0)
    def _k(self, L): return self.EA / L

    # ---------------- state ----------------
    @property
    def car_y(self): return self.car.GetPos().y
    @property
    def car_v(self): return self.car.GetPosDt().y
    @property
    def car_a(self): return self.car.GetPosDt2().y
    @property
    def sheave_angle(self): return self.hoist.GetMotorAngle()
    @property
    def sheave_omega(self): return self.hoist.GetMotorAngleDt()
    @property
    def rotor_angle(self): return self.rotor_link.GetMotorAngle()
    @property
    def rotor_omega(self): return self.rotor_link.GetMotorAngleDt()
    @property
    def door_x(self): return self.door.GetPos().x
    @property
    def door_v(self): return self.door.GetPosDt().x
    @property
    def door_a(self): return self.door.GetPosDt2().x
    @property
    def door_theta(self): return self.dmotor.GetMotorAngle()
    @property
    def door_omega(self): return self.dmotor.GetMotorAngleDt()
    @property
    def brake_gap(self):
        """Opening of each shoe from the drum, m (0 = touching)."""
        return [sgn * (b.GetPos().x - x_rest) for b, sgn, x_rest, _ in self.shoes]

    def floor_at(self):
        """Floor whose sill is within the door zone, or None."""
        fl = round(self.car_y / self.FH)
        return fl if abs(self.car_y - fl * self.FH) < 0.05 else None

    # ---------------- forces ----------------
    def _hoist_forces(self):
        R, th, om = self.R, self.sheave_angle, self.sheave_omega
        yc, vc, yw, vw = self.car_y, self.car_v, self.cw.GetPos().y, self.cw.GetPosDt().y
        zeta = self.hp["rope_damping_ratio"].value
        Lc, Lw = self._Lc(yc), self._Lw(yw)
        kc, kw = self._k(Lc), self._k(Lw)
        ec = (self.yc_ref0 + R * th) - yc + self.pre_c
        ew = (self.yw_ref0 - R * th) - yw + self.pre_w
        cc = 2 * zeta * math.sqrt(kc * self.m_hung); cw_ = 2 * zeta * math.sqrt(kw * self.m_cw)
        Tc = max(0.0, kc * ec + cc * (R * om - vc))
        Tw = max(0.0, kw * ew + cw_ * (-R * om - vw))
        self.T_car, self.T_cw = Tc, Tw
        fr_c = self.hp["guide_friction_car"].value * self.var_fric * (1 + 1.5 * self.f["guide_wear"])
        fr_w = self.hp["guide_friction_cw"].value * self.var_fric
        knock = 0.0
        if self.f["guide_wear"] > 0 and abs(vc) > 0.05:
            knock = 400 * self.f["guide_wear"] * self.rng.standard_normal() * min(abs(vc), 1.0)
        Fc = Tc - fr_c * math.tanh(vc / 0.003) + knock
        Fw = Tw - fr_w * math.tanh(vw / 0.003)
        tau_s = (Tw - Tc) * R - 30.0 * om                      # rope torques + bearing loss at the sheave
        return Fc, Fw, tau_s

    def _brake(self):
        """Shoe dynamics; returns the drum torque at the rotor (rotor axis)."""
        N = self.N
        for b, sgn, x_rest, acc in self.shoes:
            u = sgn * (b.GetPos().x - x_rest); du = sgn * b.GetPosDt().x
            F = (2500.0 if not self.brake_cmd else 0.0) - 1500.0 - 2e4 * u - 200 * du   # magnet vs. spring (opening direction)
            if u < 0:
                F += -1e6 * u - 2000 * du                      # shoe pressed on the drum
            if u > 0.0012:
                F += -1e6 * (u - 0.0012) - 2000 * du           # magnet stop
            b.EmptyAccumulator(acc); b.AccumulateForce(acc, V(sgn * F, 0, 0), b.GetPos(), False)
        engaged = all(g < 1e-4 for g in self.brake_gap)
        if engaged and not self.brake_on:
            self.brake_angle = self.sheave_angle
        self.brake_on = engaged
        th, om = self.sheave_angle, self.sheave_omega
        if self.brake_on:
            tau_s = -5e5 * (th - self.brake_angle) - 5e3 * om
        else:
            tau_s = -self.f["brake_drag"] * self.hp["brake_torque"].value * 0.15 * math.tanh(om / 0.02)
        return tau_s / N                                       # drum is on the rotor shaft

    def _door_forces(self):
        p, f = self.dp, self.f
        R = p["pulley_radius"].value
        x, v = self.door_x, self.door_v
        s, sd = R * self.door_theta - x, R * self.door_omega - v
        b = f["backlash"]
        s_eff = 0.0 if abs(s) < b else s - math.copysign(b, s)
        k = p["belt_stiffness"].value * f["belt_k_mult"]
        Fb = k * s_eff + (p["belt_damping"].value * sd if s_eff != 0.0 else 0.0)
        self.belt_force = Fb
        fc = p["rail_friction_coulomb"].value * f["friction_mult"] * self.var_fric + f["misalign"] * x
        Ff = -fc * math.tanh(v / 0.004) - p["rail_friction_viscous"].value * v
        d = p["roller_diameter"].value
        Ff += f["flat_spot_amp"] * max(0.0, math.sin(2 * math.pi * x / (math.pi * d))) ** 8 * (1 if abs(v) > 1e-3 else 0)
        stroke = p["stroke"].value
        Fs = -2e6 * x - 4e3 * v if x < 0 else (-2e6 * (x - stroke) - 4e3 * v if x > stroke else 0.0)
        # vane coupling to this floor's landing door
        Fv = 0.0
        fl = self.floor_at()
        for i, (ld, acc) in enumerate(self.ldoors):
            xl, vl = ld.GetPos().x, ld.GetPosDt().x
            Fl = 0.0
            if i == fl:
                Fv_i = 3e4 * (x - xl) + 600 * (v - vl)
                Fl += Fv_i; Fv -= Fv_i
            L = self.landings[i]
            Fl += -L["closer_force"]
            if xl < 0.10:
                Fl += -L["sill_friction"] * math.tanh(vl / 0.004)
            if xl < 0:
                Fl += -2e5 * xl - 2e3 * vl
            ld.EmptyAccumulator(acc); ld.AccumulateForce(acc, V(Fl, 0, 0), ld.GetPos(), False)
        return Fb, Fb + Ff + Fs + Fv + self.ext_force, R

    def step(self, hoist_motor_torque, door_torque):
        """hoist_motor_torque at the motor shaft; door_torque at the door pulley."""
        Fc, Fw, tau_s = self._hoist_forces()
        eta = self.hp["gear_efficiency"].value
        tm, N = hoist_motor_torque, self.N
        # worm gear losses depend on power flow; the rigid gear passes tm*N, the rest is the loss at the sheave
        tau_s += (tm * N * eta if tm * self.sheave_omega >= 0 else tm * N / eta) - tm * N
        tau_r = tm + self._brake()
        if self.f["motor_bearing"] > 0:
            tau_r += -8.0 * self.f["motor_bearing"] * math.tanh(self.rotor_omega / (0.01 * N))
        Fb, Fd, Rp = self._door_forces()
        self.car.EmptyAccumulator(self.acc_car); self.car.AccumulateForce(self.acc_car, V(0, Fc, 0), self.car.GetPos(), False)
        self.cw.EmptyAccumulator(self.acc_cw); self.cw.AccumulateForce(self.acc_cw, V(0, Fw, 0), self.cw.GetPos(), False)
        self.sheave.EmptyAccumulator(self.acc_sh); self.sheave.AccumulateTorque(self.acc_sh, V(-tau_s, 0, 0), False)
        self.rotor.EmptyAccumulator(self.acc_rot); self.rotor.AccumulateTorque(self.acc_rot, V(0, 0, tau_r), False)
        self.door.EmptyAccumulator(self.acc_door); self.door.AccumulateForce(self.acc_door, V(Fd, 0, 0), self.door.GetPos(), False)
        self.pulley.EmptyAccumulator(self.acc_pul); self.pulley.AccumulateTorque(self.acc_pul, V(0, 0, -Fb * Rp), False)
        self.hoist_fn.SetSetpoint(0.0, self.sys.GetChTime())
        self.rotor_fn.SetSetpoint(0.0, self.sys.GetChTime())
        self.dmotor_fn.SetSetpoint(door_torque, self.sys.GetChTime())
        if self.lids:
            self._move_lids()
        self.sys.DoStepDynamics(self.dt)

    def set_brake(self, on):
        """Brake command from the drive (True = magnet off, spring closes the shoes)."""
        self.brake_cmd = on

    # vibration sources the kit can feel
    def car_vibration(self):
        base = 0.03 + 0.10 * abs(self.car_v)
        bearing = 0.0
        if self.f["motor_bearing"] > 0 and abs(self.sheave_omega) > 0.1:
            w_motor = abs(self.sheave_omega) * self.N
            bearing = 0.25 * self.f["motor_bearing"] * math.sin(3.2 * w_motor * self.sys.GetChTime())
        return base * self.rng.standard_normal() + bearing

    def door_roughness(self):
        return 0.15 * self.f["roughness_mult"] * abs(self.door_v) / 0.3 * self.rng.standard_normal()

    # ---------------- poses for the viewer ----------------
    def poses(self):
        out = {}
        for name, b in self.bodies.items():
            if b.IsFixed():
                continue
            p, q = b.GetPos(), b.GetRot()
            out[name] = (p.x, p.y, p.z, q.e0, q.e1, q.e2, q.e3)
        return out
