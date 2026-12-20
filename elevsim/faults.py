"""Fault catalogue. Severity 0..1 scales each fault from healthy to clearly broken.
'scope' says where it lives: the car door (every floor) or one landing door (one floor)."""

FAULTS = {
    "roller_wear":   dict(scope="car",     note="worn hanger rollers: more friction, flat-spot knocks, rougher ride"),
    "belt_slack":    dict(scope="car",     note="toothed belt lost tension: softer, with dead band"),
    "hanger_misalign": dict(scope="car",   note="hanger out of line: friction grows along the stroke"),
    "dirty_sill":    dict(scope="landing", note="debris in one landing sill: drag in the last 10 cm"),
    "weak_closer":   dict(scope="landing", note="landing-door closer weak: door may not self-close"),
    "guide_wear":    dict(scope="hoist",   note="car guide shoes worn: more friction, knocks against the rail"),
    "brake_drag":    dict(scope="hoist",   note="brake does not fully lift: drags the drum while running"),
    "motor_bearing": dict(scope="hoist",   note="motor bearing damage: vibration at a bearing frequency, extra drag"),
    "rope_wear":     dict(scope="hoist",   note="worn/stretched ropes: lower stiffness, more bounce at stops"),
    "brake_oil":     dict(scope="hoist",   note="gear oil on the brake drum: the linings lose friction"),
    "brake_lining":  dict(scope="hoist",   note="worn brake linings not readjusted: longer plunger stroke, weaker spring"),
    "brake_stick":   dict(scope="hoist",   note="rusty brake-arm pins / plunger: slow to lift and to apply"),
    "brake_spring":  dict(scope="hoist",   note="brake spring losing force: lower holding torque"),
    "rail_joint":    dict(scope="hoist",   note="car rail joint out of line at one height (loose fishplate): a knock every pass"),
}


RAIL_JOINT_Y = 11.0       # m above floor 0: between floors 3 and 4, at a fishplate


def car_faults(name, sev):
    if name == "roller_wear":
        return dict(friction_mult=1 + 0.6 * sev, flat_spot_amp=25 * sev, roughness_mult=1 + 2 * sev)
    if name == "belt_slack":
        return dict(belt_k_mult=1 - 0.8 * sev, backlash=0.004 * sev)
    if name == "hanger_misalign":
        return dict(misalign=40 * sev)   # N per metre of opening
    if name == "guide_wear":
        return dict(guide_wear=sev)
    if name == "brake_drag":
        return dict(brake_drag=sev)
    if name == "motor_bearing":
        return dict(motor_bearing=sev)
    if name == "rope_wear":
        return dict(rope_k_mult=1 - 0.6 * sev)
    if name == "brake_oil":
        return dict(brake_mu=1 - 0.6 * sev)
    if name == "brake_lining":
        return dict(brake_wear=0.003 * sev)
    if name == "brake_stick":
        return dict(brake_stick=1200.0 * sev)
    if name == "brake_spring":
        return dict(brake_spring=1 - 0.45 * sev)
    if name == "rail_joint":
        return dict(rail_step=(RAIL_JOINT_Y, 0.0025 * sev))     # up to 2.5 mm step
    return {}


def landing_faults(name, sev, base):
    out = dict(base)
    if name == "dirty_sill":
        out["sill_friction"] = base["sill_friction"] + 35 * sev
        out["dirty_sill"] = sev                     # for the 3D: debris drawn in this sill (damage.py)
    if name == "weak_closer":
        out["closer_force"] = base["closer_force"] * (1 - 0.8 * sev)
    return out
