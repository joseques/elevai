"""Parameter profile for the first supported model: Siemens SIDOOR AT40 door operator.

Every value carries its provenance:
  "manual"   = SIDOOR AT40 system manual / EN 81 limits quoted there
  "datasheet"= Siemens data sheets 6FB1111-0AT10-3AT2 (AT40 relay) and 6FB1103-0AT10-4MB0 (M3 L motor)
  "en81"     = EN 81-20 requirement
  "estimate" = engineering estimate, to replace with measured or datasheet values
"""
from dataclasses import dataclass, field


@dataclass
class Param:
    value: float
    unit: str
    source: str
    note: str = ""


DOOR = {
    # limits
    "max_close_force": Param(150.0, "N", "manual", "external + set force must not exceed 150 N (EN 81)"),
    "manual_release_force": Param(300.0, "N", "manual", "release during DOOR CLOSE below 300 N"),
    "max_close_kinetic_energy": Param(10.0, "J", "en81"),
    # geometry / mass (typical 800 mm side-opening car + landing door)
    "stroke": Param(0.80, "m", "estimate"),
    "door_mass": Param(80.0, "kg", "estimate", "car panel + coupled landing panel; M3 allows up to 180 kg (datasheet)"),
    "pulley_radius": Param(0.02, "m", "estimate", "chosen so the M3 rated 3 N*m gives the 150 N EN 81 limit"),
    "rotor_inertia": Param(0.002, "kg*m^2", "estimate", "reflected to pulley (15:1 gear)"),
    "belt_stiffness": Param(4.0e4, "N/m", "estimate", "toothed belt, full span"),
    "belt_damping": Param(150.0, "N*s/m", "estimate"),
    "torque_constant": Param(0.75, "N*m/A", "datasheet", "M3 L: 3 N*m rated at 4 A rated, at the gearbox output"),
    "max_torque": Param(3.0, "N*m", "datasheet", "M3 L rated torque, 15:1 gear"),
    "max_door_speed": Param(0.65, "m/s", "datasheet", "M3 L speed, max."),
    "max_counterforce": Param(80.0, "N", "datasheet", "AT40: counterforce (closer), max."),
    "controller_size": Param((320, 60, 80), "mm", "datasheet", "AT40 relay W x H x D"),
    "motor_size": Param((236, 98, 63, 85), "mm", "datasheet", "M3 L length, height, motor diameter, gear width"),
    "rail_friction_coulomb": Param(12.0, "N", "estimate"),
    "rail_friction_viscous": Param(20.0, "N*s/m", "estimate"),
    "roller_diameter": Param(0.05, "m", "estimate"),
    # motion profile (SIDOOR-style parameter names)
    "max_speed_open": Param(0.50, "m/s", "estimate", "'Maximum speed OPEN'"),
    "max_speed_close": Param(0.30, "m/s", "estimate", "'Maximum speed CLOSE'; 80 kg -> 3.6 J < 10 J"),
    "accel": Param(1.0, "m/s^2", "estimate"),
    "slow_speed_end": Param(0.05, "m/s", "estimate", "'Slow speed close initial' / creep at end"),
    "slow_zone": Param(0.05, "m", "estimate"),
    "idle_force_close": Param(40.0, "N", "estimate", "'Idle torque (power) CLOSE' held at closed end"),
    "idle_force_open": Param(25.0, "N", "estimate"),
    "obstacle_time": Param(0.15, "s", "estimate", "time at force limit before reversal"),
}

# Landing doors differ per floor: each has its own closer and its own sill.
LANDING_DEFAULT = {
    "closer_force": Param(30.0, "N", "estimate", "weight/spring that self-closes landing door"),
    "sill_friction": Param(4.0, "N", "estimate"),
}

SENSORS = {
    "rate_hz": 1000,
    "current_noise_a": 0.03,      # clamp meter noise
    "current_lpf_hz": 150.0,
    "accel_noise_ms2": 0.08,      # MEMS accelerometer on car-door hanger
    "encoder_ppr": 2048,
}
