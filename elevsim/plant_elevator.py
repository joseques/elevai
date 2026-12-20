"""The whole elevator in one Project Chrono system.

Bodies: car (vertical prismatic on its guide rails), counterweight (same), traction sheave
(revolute, driven through the gearbox by the motor torque), and the SIDOOR door equipment
mounted on the car (door panel on a prismatic joint relative to the car, belt pulley on a
revolute joint driven by the door motor). Ropes are elastic: their stiffness is EA/L with
the free length L changing as the car moves, so bounce changes floor by floor.

Coordinates: y up (m), floor 0 sill at y=0. Positive sheave angle raises the car.
"""
import math
import pychrono as chrono

G = 9.81


class ElevatorPlant:
    def __init__(self, hp, dp, rng, landings, faults=None, load_kg=0.0, start_floor=0, dt=1e-3):
        self.hp, self.dp, self.rng, self.dt, self.landings = hp, dp, rng, dt, landings
        self.f = {**dict(guide_wear=0.0, brake_drag=0.0, motor_bearing=0.0, rope_k_mult=1.0,
                         friction_mult=1.0, flat_spot_amp=0.0, roughness_mult=1.0, belt_k_mult=1.0,
                         backlash=0.0, misalign=0.0), **(faults or {})}
        v = lambda k: hp[k].value
        self.R, self.N = v("sheave_radius"), v("gear_ratio")
        self.FH, self.top = v("floor_height"), v("headroom_y")
        self.m_car = v("car_mass") + load_kg            # car body itself
        self.m_hung = self.m_car + dp["door_mass"].value + 1.0   # + door panel and pulley riding on it
        self.m_cw = v("cw_mass")
        self.var_fric = 1.0 + 0.06 * rng.standard_normal()

        s = self.sys = chrono.ChSystemNSC()
        s.SetGravitationalAcceleration(chrono.ChVector3d(0, -G, 0))
        ground = self.ground = chrono.ChBody(); ground.SetFixed(True); s.Add(ground)
        vert = chrono.QuatFromAngleX(-math.pi / 2)   # prismatic axis (local Z) along global Y

        y0 = start_floor * self.FH
        self.car = chrono.ChBody(); self.car.SetMass(self.m_car); self.car.SetPos(chrono.ChVector3d(0, y0, 0))
        s.Add(self.car)
        jc = chrono.ChLinkLockPrismatic(); jc.Initialize(self.car, ground, chrono.ChFramed(chrono.ChVector3d(0, y0, 0), vert)); s.Add(jc)
        # counterweight hangs so that ropes are taut at the start floor
        self.cw0 = self.top - 1.0 - (y0 - 0.0) - 2.0
        self.cw = chrono.ChBody(); self.cw.SetMass(self.m_cw); self.cw.SetPos(chrono.ChVector3d(2.5, self.cw0, 0))
        s.Add(self.cw)
        jw = chrono.ChLinkLockPrismatic(); jw.Initialize(self.cw, ground, chrono.ChFramed(chrono.ChVector3d(2.5, self.cw0, 0), vert)); s.Add(jw)

        self.sheave = chrono.ChBody(); self.sheave.SetMass(200.0)
        J = v("sheave_inertia") + v("motor_inertia") * self.N ** 2   # everything reflected to the sheave
        self.sheave.SetInertiaXX(chrono.ChVector3d(J, J, J)); self.sheave.SetPos(chrono.ChVector3d(1.25, self.top, 0))
        s.Add(self.sheave)
        self.hoist = chrono.ChLinkMotorRotationTorque()
        self.hoist.Initialize(self.sheave, ground, chrono.ChFramed(chrono.ChVector3d(1.25, self.top, 0)))
        self.hoist_fn = chrono.ChFunctionSetpoint(); self.hoist.SetTorqueFunction(self.hoist_fn); s.Add(self.hoist)

        # ropes: references at the start, pre-stretched by the static load
        self.yc_ref0, self.yw_ref0 = y0, self.cw0
        self.EA = v("rope_EA") * self.f["rope_k_mult"]
        self.pre_c = self.m_hung * G / self._k(self._Lc(y0))
        self.pre_w = self.m_cw * G / self._k(self._Lw(self.cw0))
        self.acc_car, self.acc_cw, self.acc_sh = self.car.AddAccumulator(), self.cw.AddAccumulator(), self.sheave.AddAccumulator()
        self.brake_on, self.brake_angle = True, 0.0
        self.T_car = self.T_cw = 0.0

        # --- door equipment on the car -------------------------------------
        dpv = lambda k: dp[k].value
        self.door = chrono.ChBody(); self.door.SetMass(dpv("door_mass")); self.door.SetPos(chrono.ChVector3d(0, y0, 0))
        s.Add(self.door)
        jd = chrono.ChLinkLockPrismatic(); jd.Initialize(self.door, self.car, chrono.ChFramed(chrono.ChVector3d(0, y0, 0), chrono.QuatFromAngleY(math.pi / 2)))
        s.Add(jd)
        self.pulley = chrono.ChBody(); self.pulley.SetMass(1.0); I = dpv("rotor_inertia")
        self.pulley.SetInertiaXX(chrono.ChVector3d(I, I, I)); self.pulley.SetPos(chrono.ChVector3d(0, y0 + 2.5, 0)); s.Add(self.pulley)
        self.dmotor = chrono.ChLinkMotorRotationTorque()
        self.dmotor.Initialize(self.pulley, self.car, chrono.ChFramed(chrono.ChVector3d(0, y0 + 2.5, 0)))
        self.dmotor_fn = chrono.ChFunctionSetpoint(); self.dmotor.SetTorqueFunction(self.dmotor_fn); s.Add(self.dmotor)
        self.acc_door, self.acc_pul = self.door.AddAccumulator(), self.pulley.AddAccumulator()
        self.ext_force, self.belt_force = 0.0, 0.0

    # ---------------- rope geometry ----------------
    def _Lc(self, y): return max(self.top - (y + 2.6), 1.0)        # car crosshead ~2.6 m above the sill
    def _Lw(self, y): return max(self.top - y, 1.0)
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
    def door_x(self): return self.door.GetPos().x
    @property
    def door_v(self): return self.door.GetPosDt().x
    @property
    def door_a(self): return self.door.GetPosDt2().x
    @property
    def door_theta(self): return self.dmotor.GetMotorAngle()
    @property
    def door_omega(self): return self.dmotor.GetMotorAngleDt()

    def floor_at(self):
        """Floor whose sill is within the door zone, or None."""
        fl = round(self.car_y / self.FH)
        return fl if abs(self.car_y - fl * self.FH) < 0.05 else None

    # ---------------- forces ----------------
    def _hoist_forces(self):
        R, th, om = self.R, self.sheave_angle, self.sheave_omega
        yc, vc, yw, vw = self.car_y, self.car_v, self.cw.GetPos().y, self.cw.GetPosDt().y
        zeta = self.hp["rope_damping_ratio"].value
        # car rope: reference end moves up with R*theta
        Lc, Lw = self._Lc(yc), self._Lw(yw)
        kc, kw = self._k(Lc), self._k(Lw)
        ec = (self.yc_ref0 + R * th) - yc + self.pre_c
        ew = (self.yw_ref0 - R * th) - yw + self.pre_w
        cc = 2 * zeta * math.sqrt(kc * self.m_hung); cw_ = 2 * zeta * math.sqrt(kw * self.m_cw)
        Tc = max(0.0, kc * ec + cc * (R * om - vc))
        Tw = max(0.0, kw * ew + cw_ * (-R * om - vw))
        self.T_car, self.T_cw = Tc, Tw
        # guide friction (+ worn shoes knock against the rail)
        fr_c = self.hp["guide_friction_car"].value * self.var_fric * (1 + 1.5 * self.f["guide_wear"])
        fr_w = self.hp["guide_friction_cw"].value * self.var_fric
        knock = 0.0
        if self.f["guide_wear"] > 0 and abs(vc) > 0.05:
            knock = 400 * self.f["guide_wear"] * self.rng.standard_normal() * min(abs(vc), 1.0)
        Fc = Tc - fr_c * math.tanh(vc / 0.003) + knock
        Fw = Tw - fr_w * math.tanh(vw / 0.003)
        # sheave: rope torques, brake, brake drag, gear losses handled by the drive (efficiency)
        tau = (Tw - Tc) * R
        if self.brake_on:
            tau += -5e5 * (th - self.brake_angle) - 5e3 * om
        else:
            tau += -self.f["brake_drag"] * self.hp["brake_torque"].value * 0.15 * math.tanh(om / 0.02)
        tau += -30.0 * om                                     # bearing/gear viscous loss at the sheave
        return Fc, Fw, tau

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
        fl = self.floor_at()
        Fl = 0.0
        if fl is not None and 0 <= fl < len(self.landings):     # coupled to this floor's landing door
            L = self.landings[fl]
            Fl = -L["closer_force"]
            if x < 0.10:
                Fl += -L["sill_friction"] * math.tanh(v / 0.004)
        stroke = p["stroke"].value
        Fs = -2e6 * x - 4e3 * v if x < 0 else (-2e6 * (x - stroke) - 4e3 * v if x > stroke else 0.0)
        return Fb, Fb + Ff + Fl + Fs + self.ext_force, R

    def step(self, hoist_motor_torque, door_torque):
        """hoist_motor_torque at the motor shaft; door_torque at the door pulley."""
        Fc, Fw, tau = self._hoist_forces()
        eta = self.hp["gear_efficiency"].value
        tm = hoist_motor_torque * self.N
        tau += tm * eta if tm * self.sheave_omega >= 0 else tm / eta    # worm gear losses depend on power flow
        if self.f["motor_bearing"] > 0:
            tau += -8.0 * self.f["motor_bearing"] * self.N * math.tanh(self.sheave_omega / 0.01)
        Fb, Fd, Rp = self._door_forces()
        V = chrono.ChVector3d
        self.car.EmptyAccumulator(self.acc_car); self.car.AccumulateForce(self.acc_car, V(0, Fc, 0), self.car.GetPos(), False)
        self.cw.EmptyAccumulator(self.acc_cw); self.cw.AccumulateForce(self.acc_cw, V(0, Fw, 0), self.cw.GetPos(), False)
        self.sheave.EmptyAccumulator(self.acc_sh); self.sheave.AccumulateTorque(self.acc_sh, V(0, 0, tau), False)
        self.door.EmptyAccumulator(self.acc_door); self.door.AccumulateForce(self.acc_door, V(Fd, 0, 0), self.door.GetPos(), False)
        self.pulley.EmptyAccumulator(self.acc_pul); self.pulley.AccumulateTorque(self.acc_pul, V(0, 0, -Fb * Rp), False)
        self.hoist_fn.SetSetpoint(0.0, self.sys.GetChTime())
        self.dmotor_fn.SetSetpoint(door_torque, self.sys.GetChTime())
        self.sys.DoStepDynamics(self.dt)

    def set_brake(self, on):
        if on and not self.brake_on:
            self.brake_angle = self.sheave_angle
        self.brake_on = on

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
