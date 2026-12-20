"""Runs an elevator for N trips with a given fault and returns what the kit recorded per door cycle."""
import numpy as np
from .bus import Bus
from .model_sidoor_at40 import DOOR, LANDING_DEFAULT, SENSORS
from .plant_door import DoorPlant
from .door_controller import DoorController
from .car_controller import CarController
from .sensors import ClampCurrent, HangerAccelerometer
from .kit import Kit, features
from . import faults as F

DT = 1e-3


def run(n_trips, n_floors=6, fault=None, severity=0.0, fault_floor=3, seed=0, building_seed=7):
    """building_seed fixes the hardware (each landing door); seed is the day-to-day usage."""
    rng = np.random.default_rng(seed)
    brng = np.random.default_rng(building_seed)
    bus, car = Bus(), CarController(n_floors, rng)
    kit = Kit(bus.tap(), ClampCurrent(rng, SENSORS["current_noise_a"], SENSORS["current_lpf_hz"], DT),
              HangerAccelerometer(rng, SENSORS["accel_noise_ms2"]))
    # each landing door is its own piece of hardware
    base = {k: v.value for k, v in LANDING_DEFAULT.items()}
    landings = []
    for fl in range(n_floors):
        L = dict(closer_force=base["closer_force"] * brng.uniform(0.8, 1.2),
                 sill_friction=base["sill_friction"] * brng.uniform(0.6, 1.5))
        if fault and F.FAULTS[fault]["scope"] == "landing" and fl == fault_floor:
            L = F.landing_faults(fault, severity, L)
        landings.append(L)
    cf = F.car_faults(fault, severity) if fault and F.FAULTS[fault]["scope"] == "car" else {}

    out, t = [], 0.0
    for _ in range(n_trips):
        floor, direction, travel = car.next_trip()
        bus.drive(t, "direction", direction); bus.drive(t, "car_moving", 1)
        t += travel
        bus.drive(t, "car_moving", 0); bus.drive(t, "floor", floor)
        out.append(dict(floor=floor, **door_cycle(t, bus, kit, landings[floor], cf, rng)))
        t += out[-1]["duration"]
    return out


def door_cycle(t0, bus, kit, landing, cf, rng, trace=None, force_nuisance=None):
    plant = DoorPlant(DOOR, rng, faults=cf, landing=landing, dt=DT)
    ctl = DoorController(DOOR, SENSORS["encoder_ppr"], DT)
    dwell = CarController.dwell(type("x", (), {"rng": rng})())
    push = rng.random() < 0.05          # someone holds the door with a hand while it closes
    curtain = rng.random() < 0.08       # someone walks through the light curtain while it closes
    if force_nuisance is not None:
        push = curtain = force_nuisance
    phase, t_open_done, t_close, closed_since, push_t, lc_t = "open", None, None, None, None, 0.0
    n, max_steps = 0, 30000
    bus.drive(t0, "cmd_open", 1); bus.drive(t0, "cmd_close", 0); bus.drive(t0, "light_curtain", 0)
    while n < max_steps:
        t = t0 + n * DT
        x = plant.x
        bus.drive(t, "door_closed", int(x < 0.004))
        if phase == "open" and bus.read("door_opened"):
            phase, t_open_done = "dwell", t
        if phase == "dwell" and t - t_open_done > dwell:
            phase, t_close = "close", t
            bus.drive(t, "cmd_open", 0); bus.drive(t, "cmd_close", 1)
        if phase == "close":
            if curtain and 0.3 < x < 0.5:
                bus.drive(t, "light_curtain", 1); bus.drive(t, "cmd_open", 1); bus.drive(t, "cmd_close", 0)
                curtain, phase, lc_t = False, "open", t
            if push and push_t is None and x < 0.4:
                push_t = t
            plant.ext_force = 90.0 if (push_t is not None and t - push_t < 0.5) else 0.0
            if bus.read("door_closed"):
                closed_since = closed_since or t
                if t - closed_since > 0.5:
                    break
            else:
                closed_since = None
        if bus.read("light_curtain") and t - lc_t > 0.4:   # the person has walked through
            bus.drive(t, "light_curtain", 0)
        torque, i_motor = ctl.step(t, bus, plant.theta)
        plant.step(t, torque)
        kit.sample(t, i_motor, plant.a, plant.roughness_accel())
        if trace is not None:
            trace.append((t - t0, plant.x, plant.v, i_motor, ctl.state, plant.belt_force))
        n += 1
    bus.drive(t0 + n * DT, "cmd_close", 0)
    cyc = kit.flush()
    if trace is not None:
        trace.append(cyc)
    return dict(duration=n * DT, feats=features(cyc), stuck=n >= max_steps)


def trace_cycle(fault=None, severity=0.0, floor=3, seed=0, building_seed=7, nuisance=False):
    """One door cycle at one floor with full ground truth, for plots and the 3D viewer."""
    rng = np.random.default_rng(seed); brng = np.random.default_rng(building_seed)
    base = {k: v.value for k, v in LANDING_DEFAULT.items()}
    landings = [dict(closer_force=base["closer_force"] * brng.uniform(0.8, 1.2),
                     sill_friction=base["sill_friction"] * brng.uniform(0.6, 1.5)) for _ in range(6)]
    L = landings[floor]
    if fault and F.FAULTS[fault]["scope"] == "landing":
        L = F.landing_faults(fault, severity, L)
    cf = F.car_faults(fault, severity) if fault and F.FAULTS[fault]["scope"] == "car" else {}
    bus = Bus(); bus.drive(0, "floor", floor)
    kit = Kit(bus.tap(), ClampCurrent(rng, SENSORS["current_noise_a"], SENSORS["current_lpf_hz"], DT),
              HangerAccelerometer(rng, SENSORS["accel_noise_ms2"]))
    tr = []
    r = door_cycle(0.0, bus, kit, L, cf, rng, trace=tr, force_nuisance=nuisance)
    kitarr = tr.pop()
    return r, tr, kitarr
