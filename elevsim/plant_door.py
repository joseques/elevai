"""Door mechanics in Project Chrono: motor -> pulley -> toothed belt -> car door coupled to the landing door.

x = door opening in metres (0 = closed, stroke = fully open). Positive motor torque opens.
"""
import math
import numpy as np
import pychrono as chrono


class DoorPlant:
    def __init__(self, p, rng, faults=None, landing=None, dt=1e-3):
        self.p, self.rng, self.dt = p, rng, dt
        self.f = {**dict(friction_mult=1.0, flat_spot_amp=0.0, roughness_mult=1.0, belt_k_mult=1.0,
                      backlash=0.0, misalign=0.0), **(faults or {})}
        self.landing = landing  # dict: closer_force, sill_friction (this floor, incl. faults)
        # per-cycle variation (temperature, lubrication, mains voltage)
        self.var_fric = 1.0 + 0.06 * rng.standard_normal()

        self.sys = chrono.ChSystemNSC()
        self.sys.SetGravitationalAcceleration(chrono.ChVector3d(0, 0, 0))
        ground = chrono.ChBody(); ground.SetFixed(True); self.sys.Add(ground)

        self.door = chrono.ChBody(); self.door.SetMass(p["door_mass"].value)
        self.sys.Add(self.door)
        prism = chrono.ChLinkLockPrismatic()  # slides along global X
        prism.Initialize(self.door, ground, chrono.ChFramed(chrono.ChVector3d(0, 0, 0), chrono.QuatFromAngleY(math.pi / 2)))
        self.sys.Add(prism)

        self.pulley = chrono.ChBody(); self.pulley.SetMass(1.0)
        I = p["rotor_inertia"].value
        self.pulley.SetInertiaXX(chrono.ChVector3d(I, I, I)); self.pulley.SetPos(chrono.ChVector3d(0, 0.5, 0))
        self.sys.Add(self.pulley)
        self.motor = chrono.ChLinkMotorRotationTorque()
        self.motor.Initialize(self.pulley, ground, chrono.ChFramed(chrono.ChVector3d(0, 0.5, 0)))
        self.torque_fn = chrono.ChFunctionSetpoint()
        self.motor.SetTorqueFunction(self.torque_fn)
        self.sys.Add(self.motor)

        self.acc_door = self.door.AddAccumulator()
        self.acc_pulley = self.pulley.AddAccumulator()
        self.ext_force = 0.0   # passengers pushing the door, obstacles
        self.belt_force = 0.0

    # --- state -------------------------------------------------------------
    @property
    def x(self): return self.door.GetPos().x
    @property
    def v(self): return self.door.GetPosDt().x
    @property
    def a(self): return self.door.GetPosDt2().x
    @property
    def theta(self): return self.motor.GetMotorAngle()
    @property
    def omega(self): return self.motor.GetMotorAngleDt()

    def _forces(self):
        p, f, L = self.p, self.f, self.landing
        R = p["pulley_radius"].value
        x, v = self.x, self.v
        # belt with optional slack (backlash dead band)
        s, sd = R * self.theta - x, R * self.omega - v
        b = f["backlash"]
        s_eff = 0.0 if abs(s) < b else s - math.copysign(b, s)
        k = p["belt_stiffness"].value * f["belt_k_mult"]
        Fb = k * s_eff + (p["belt_damping"].value * sd if s_eff != 0.0 else 0.0)
        self.belt_force = Fb
        # rail friction (smoothed Coulomb + viscous), roller flat spot, hanger misalignment
        fc = p["rail_friction_coulomb"].value * f["friction_mult"] * self.var_fric + f["misalign"] * x
        Ff = -fc * math.tanh(v / 0.004) - p["rail_friction_viscous"].value * v
        d = p["roller_diameter"].value
        Ff += f["flat_spot_amp"] * max(0.0, math.sin(2 * math.pi * x / (math.pi * d))) ** 8 * (1 if abs(v) > 1e-3 else 0)
        # landing door: self-closer pulls towards closed, sill friction acts in the last 10 cm
        Fl = -L["closer_force"]
        if x < 0.10:
            Fl += -L["sill_friction"] * math.tanh(v / 0.004)
        # end stops
        stroke = p["stroke"].value
        Fs = 0.0
        if x < 0: Fs = -2e6 * x - 4e3 * v
        elif x > stroke: Fs = -2e6 * (x - stroke) - 4e3 * v
        return Fb, Fb + Ff + Fl + Fs + self.ext_force, R

    def step(self, t, torque_cmd):
        Fb, Fdoor, R = self._forces()
        self.door.EmptyAccumulator(self.acc_door)
        self.door.AccumulateForce(self.acc_door, chrono.ChVector3d(Fdoor, 0, 0), self.door.GetPos(), False)
        self.pulley.EmptyAccumulator(self.acc_pulley)
        self.pulley.AccumulateTorque(self.acc_pulley, chrono.ChVector3d(0, 0, -Fb * R), False)
        self.torque_fn.SetSetpoint(torque_cmd, self.sys.GetChTime())
        self.sys.DoStepDynamics(self.dt)

    def roughness_accel(self):
        """Broadband roller/rail vibration seen at the hanger, grows with speed and wear."""
        return 0.15 * self.f["roughness_mult"] * abs(self.v) / 0.3 * self.rng.standard_normal()
