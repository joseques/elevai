"""Full-physics run: one Chrono system for the whole elevator, trip after trip.
Each trip = travel (hoist physics, brake, leveling) + door cycle at the arrival floor (door physics on the car).
The kit records both, only through its taps and clamp-on sensors."""
import math
import numpy as np
from .bus import Bus
from .model_sidoor_at40 import DOOR, LANDING_DEFAULT, SENSORS
from .model_machine import HOIST
from .plant_elevator import ElevatorPlant, G
from .door_controller import DoorController
from .drive import Drive
from .sensors import ClampCurrent
from . import faults as F

DT = 1e-3
KIT_COLS = ("t", "i_hoist", "acc_car", "i_door", "acc_door", "i_brake", "acc_mr",
            "dir_up", "dir_down", "brake_release", "door_zone", "floor", "load_kg",
            "cmd_open", "cmd_close", "door_opened", "door_closed", "obstacle", "light_curtain")
COL = {k: i for i, k in enumerate(KIT_COLS)}


def make_landings(n, building_seed):
    brng = np.random.default_rng(building_seed)
    base = {k: v.value for k, v in LANDING_DEFAULT.items()}
    return [dict(closer_force=base["closer_force"] * brng.uniform(0.8, 1.2),
                 sill_friction=base["sill_friction"] * brng.uniform(0.6, 1.5)) for _ in range(n)]


class Run:
    def __init__(self, fault=None, severity=0.0, fault_floor=3, seed=0, building_seed=7, trace=False, visuals=True,
                 mode="vvvf", extra_faults=None):
        self.rng = rng = np.random.default_rng(seed)
        n = int(HOIST["floors"].value)
        self.landings = make_landings(n, building_seed)
        if fault and F.FAULTS[fault]["scope"] == "landing":
            self.landings[fault_floor] = F.landing_faults(fault, severity, self.landings[fault_floor])
        cf = F.car_faults(fault, severity) if fault and F.FAULTS[fault]["scope"] in ("car", "hoist") else {}
        cf = {**cf, **(extra_faults or {})}    # direct plant parameters (e.g. brake wear state)
        self.plant = ElevatorPlant(HOIST, DOOR, rng, self.landings, faults=cf, start_floor=0, dt=DT, visuals=visuals)
        self.bus = Bus(); self.drive = Drive(HOIST, DT, mode)
        self.clamp_h = ClampCurrent(rng, 0.15, 50.0, DT)
        self.clamp_d = ClampCurrent(rng, SENSORS["current_noise_a"], SENSORS["current_lpf_hz"], DT)
        self.clamp_b = ClampCurrent(rng, 0.004, 200.0, DT)      # small clamp on the brake coil wire
        self.floor, self.t, self.load = 0, 0.0, 0.0
        self.trace = trace

    # ------------------------------------------------------------------
    def _sample(self, rows, i_h, i_d, tr):
        p, b = self.plant, self.bus
        acc_car = p.car_a + p.car_vibration() + 0.05 * self.rng.standard_normal()
        acc_door = p.door_a + p.door_roughness() + SENSORS["accel_noise_ms2"] * self.rng.standard_normal()
        rows.append((self.t, self.clamp_h.read(i_h), acc_car, self.clamp_d.read(i_d), acc_door,
                     self.clamp_b.read(p.i_brake), p.mr_vibration(),
                     *[b.read(k, 0) for k in KIT_COLS[7:]]))
        if tr is not None:
            tr.append((self.t, p.car_y, p.car_v, p.door_x, p.door_v, p.T_car, p.T_cw, self.drive.torque, i_h, i_d))

    def trip(self, dest=None, doors=True):
        """One trip. doors=False skips the door cycle (faster, for hoist-only studies)."""
        rng, p, b = self.rng, self.plant, self.bus
        n = int(HOIST["floors"].value); FH = HOIST["floor_height"].value
        if dest is None:
            dest = int(rng.integers(n))
            while dest == self.floor:
                dest = int(rng.integers(n))
        origin = self.floor
        rows, tr = [], ([] if self.trace else None)
        t_start = self.t
        # load weighing (kit taps it; +-15 kg noise)
        b.drive(self.t, "load_kg", round(self.load + 15 * rng.standard_normal()))
        pre = (p.T_car - p.T_cw) * p.R / (p.N * HOIST["gear_efficiency"].value)
        self.drive.start(dest * FH, p.car_y, p.sheave_angle, pre)
        dctl = DoorController(DOOR, SENSORS["encoder_ppr"], DT); dctl.prev_pos = 0.0
        steps = 0
        # ---- travel ----
        while self.drive.state != "IDLE" and steps < 60000:
            fl = p.floor_at()
            in_zone = abs(p.car_y - dest * FH) < HOIST["level_zone"].value
            b.drive(self.t, "door_zone", int(fl is not None and abs(p.car_y - fl * FH) < 0.03))
            tau, i_h, brake = self.drive.step(b, self.t, p.sheave_angle, p.sheave_omega, in_zone)
            p.set_brake(brake)
            dtq, _ = dctl.step(self.t, b, p.door_theta)
            p.step(tau, dtq)
            self._sample(rows, i_h, 0.0, tr)
            self.t += DT; steps += 1
        # settle: the car hangs on the brake with the motor off (rollback shows here)
        for _ in range(300):
            p.set_brake(True); p.step(0.0, 0.0)
            self._sample(rows, 0.0, 0.0, tr)
            self.t += DT
        level_err = p.car_y - dest * FH
        b.drive(self.t, "floor", dest)
        travel_steps = len(rows)
        if not doors:
            self.floor = dest
            self.t += float(rng.uniform(5, 30))
            return dict(dest=dest, origin=origin, level_err=level_err, travel_steps=travel_steps, stuck=steps >= 60000,
                        kit=np.array(rows, dtype=float), trace=tr, load_before=self.load, load=self.load)
        # ---- door cycle at the floor (passengers change, load changes) ----
        dwell = float(rng.uniform(2.0, 4.0))
        curtain = rng.random() < 0.08
        phase, t_open, closed_since, lc_t = "open", None, None, -1.0
        b.drive(self.t, "cmd_open", 1); b.drive(self.t, "cmd_close", 0); b.drive(self.t, "light_curtain", 0)
        new_load = float(np.clip(rng.choice([0, 75, 150, 225, 300]) + 20 * rng.standard_normal(), 0, 450))
        k = 0
        while k < 30000:
            x = p.door_x
            b.drive(self.t, "door_closed", int(x < 0.004))
            if phase == "open" and b.read("door_opened"):
                phase, t_open = "dwell", self.t
                self._set_load(new_load)
            if phase == "dwell" and self.t - t_open > dwell:
                phase = "close"; b.drive(self.t, "cmd_open", 0); b.drive(self.t, "cmd_close", 1)
            if phase == "close":
                if curtain and 0.3 < x < 0.5:
                    b.drive(self.t, "light_curtain", 1); b.drive(self.t, "cmd_open", 1); b.drive(self.t, "cmd_close", 0)
                    curtain, phase, lc_t = False, "open", self.t
                if b.read("door_closed"):
                    closed_since = closed_since or self.t
                    if self.t - closed_since > 0.5:
                        break
                else:
                    closed_since = None
            if b.read("light_curtain") and self.t - lc_t > 0.4:
                b.drive(self.t, "light_curtain", 0)
            dtq, i_d = dctl.step(self.t, b, p.door_theta)
            p.set_brake(True)
            p.step(0.0, dtq)
            self._sample(rows, 0.0, i_d, tr)
            self.t += DT; k += 1
        b.drive(self.t, "cmd_close", 0)
        self.floor = dest
        self.t += float(rng.uniform(5, 30))       # idle between calls: nothing moves, not simulated
        arr = np.array(rows, dtype=float)
        return dict(dest=dest, origin=origin, level_err=level_err, travel_steps=travel_steps,
                    stuck=k >= 30000 or steps >= 60000, kit=arr, trace=tr, load_before=self.load_prev, load=self.load)

    def _set_load(self, kg):
        self.load_prev = self.load
        delta = kg - self.load
        self.load = kg
        self.plant.car.SetMass(self.plant.car.GetMass() + delta)
        self.plant.m_car += delta; self.plant.m_hung += delta

    load_prev = 0.0
