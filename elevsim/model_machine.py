"""Parameter profile for the hoist side: a typical Buenos Aires mid-rise traction elevator
(geared machine, 1:1 roping, VVVF drive retrofit). All values are engineering estimates
until we have a real installation's data plate and drawings."""
from .model_sidoor_at40 import Param

HOIST = {
    "floors": Param(6, "-", "estimate"),
    "floor_height": Param(3.2, "m", "estimate"),
    "rated_load": Param(450.0, "kg", "estimate", "6 persons"),
    "car_mass": Param(600.0, "kg", "estimate", "car frame + cabin + door equipment"),
    "cw_mass": Param(802.5, "kg", "estimate", "car + 45% of rated load"),
    "sheave_radius": Param(0.30, "m", "estimate"),
    "gear_ratio": Param(45.0, "-", "estimate", "worm gear"),
    "gear_efficiency": Param(0.70, "-", "estimate", "worm gear, driving"),
    "motor_inertia": Param(0.06, "kg*m^2", "estimate", "rotor + brake drum, motor side"),
    "sheave_inertia": Param(6.0, "kg*m^2", "estimate", "sheave + gear wheel, sheave side"),
    "rope_EA": Param(1.4e7, "N", "estimate", "4 ropes x 10 mm, effective modulus"),
    "rope_damping_ratio": Param(0.04, "-", "estimate"),
    "headroom_y": Param(6 * 3.2 + 1.5, "m", "estimate", "sheave height above floor 0"),
    "guide_friction_car": Param(60.0, "N", "estimate", "sliding guide shoes"),
    "guide_friction_cw": Param(40.0, "N", "estimate"),
    "rated_speed": Param(1.0, "m/s", "estimate"),
    "accel": Param(0.6, "m/s^2", "estimate"),
    "jerk": Param(0.9, "m/s^3", "estimate"),
    "leveling_speed": Param(0.05, "m/s", "estimate"),
    "slowdown_distance": Param(0.0, "m", "derived", "computed from speed profile"),
    "level_zone": Param(0.008, "m", "estimate", "door-zone / leveling vane half width"),
    "brake_torque": Param(900.0, "N*m", "estimate", "at motor shaft x gear => holds 125% load"),
    "motor_torque_constant": Param(1.6, "N*m/A", "estimate", "torque-producing current, motor side"),
    "motor_magnetizing_current": Param(4.0, "A", "estimate"),
}
