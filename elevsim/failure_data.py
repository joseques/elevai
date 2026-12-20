"""Real-world failure data per component, to calibrate faults.py and to draw realistic fleets.

Every number carries its source (key into SOURCES). Nothing here changes the plant: it is
reference data plus small helpers. Read docs/datos_reales_fallas.md for the discussion.
"""
import numpy as np

SOURCES = {
    "hangzhou": "Appl. Sci. 2025, 15(15), 8644 (MDPI), Table 1-4: 19,930 emergency interventions in 2023 "
                "over 211,432 elevators of one Chinese city. https://www.mdpi.com/2076-3417/15/15/8644",
    "asme_a17_6": "ASME A17.6 Table 1.10.1.2-1 as summarised by Elevator World (Inspection of Elevator Ropes, "
                  "Part One) and TSSA (ED Rope Replacement Criteria).",
    "rope_stretch": "Elevator World, 'Traction Elevators: A Comparative Study on Wire Rope Stretch' (AISI, CIMAF, "
                    "Hanes data).",
    "ziehl_abegg": "ZIEHL-ABEGG ZAS operating instructions, regular maintenance (worm-gear elevator machine).",
    "brake_test": "IOS Press ATDE 10.3233/ATDE231158: field test of an elevator drum brake (GB limits).",
    "motor_surveys": "EPRI 1982, IEEE-IAS 1985, Thorsen & Dalva 1995, Bonnett & Yung 2008 (via reliamag.com).",
    "iso20816": "ISO 20816-3 group 2 (15-300 kW) zone limits, as quoted by vibromera.eu (check vs. standard).",
    "ride": "Lift & Escalator Library paper 00000087 (ride quality): industry practice < 25 milli-g p-p.",
}

# --- 1. How often each subsystem fails (share of real emergency interventions) ------------------
# Hangzhou 2023: 19,930 interventions / 211,432 elevators = 0.094 per elevator-year.
INTERVENTIONS_PER_ELEVATOR_YEAR = 19930 / 211432          # source: hangzhou

SUBSYSTEM_SHARE = {                                       # source: hangzhou, Table 1 (fraction of all)
    "door": 0.2634, "human": 0.2284, "external": 0.1213, "electrical_control": 0.1058,
    "safety_protection": 0.0999, "electric_drive": 0.0863, "car": 0.0342, "traction": 0.0328,
    "guiding_balancing": 0.0279,
}

# Sub-causes that match a fault already modelled in faults.py (fraction of ALL interventions).
SIM_FAULT_SHARE = {
    "dirty_sill":      0.1177,   # 'door blocked by garbage' (human, Table 3): the single biggest cause
    "roller_wear":     0.0152,   # 'hanger wheel damage' (door, Table 2)
    "belt_slack":      0.0437,   # 'door operator' (door, Table 2): belt, motor and board together, upper bound
    "hanger_misalign": 0.0078,   # 'guiding system' of the door (Table 2)
    "weak_closer":     None,     # not separated in the source (inside 'others' 6.93 %)
    "guide_wear":      0.0279,   # 'guiding and weight balancing' (Table 1), upper bound: includes counterweight
    "rail_joint":      None,     # inside 'guiding and weight balancing'
    "rope_wear":       0.0328,   # 'traction system' (Table 1): ropes + sheave, upper bound
    "brake_drag":      None,     # brake sits in 'traction' or 'safety protection'; not split out
    "motor_bearing":   None,     # see MOTOR_SHARE: about half of drive-motor failures are bearings
}
# Faults the source counts but the simulator does not model yet (fraction of all interventions):
NOT_MODELLED = {
    "door_lock_fault": 0.0620, "door_contact_switch": 0.0273, "door_knife_roller_clearance": 0.0211,
    "interlock": 0.0087, "safety_edge_light_curtain": 0.0083, "door_deformed_by_abuse": 0.0234,
    "power_fault": 0.0248, "water_ingress": 0.0169, "machine_room_overtemperature": 0.0062,
}

# Induction-motor failures by part (fraction), source: motor_surveys.
MOTOR_SHARE = {
    "EPRI_1982":       dict(bearings=0.41, stator=0.36, rotor=0.09, other=0.14),
    "IEEE_IAS_1985":   dict(bearings=0.44, stator=0.26, rotor=0.08, other=0.22),
    "Bonnett_2008":    dict(bearings=0.51, stator=0.16, rotor=0.05, other=0.28),
}
MOTOR_FAILURES_PER_UNIT_YEAR = (0.031, 0.071)           # range across surveys, source: motor_surveys

# --- 2. Real limits: where 'severity = 1' should sit -------------------------------------------
LIMITS = {
    "rope_diameter_loss_discard": (0.0625, "fraction of nominal, ropes > 8 mm, normal wear", "asme_a17_6"),
    "rope_diameter_loss_discard_rouge": (0.03125, "fraction, with rouge (internal corrosion)", "asme_a17_6"),
    "rope_crown_breaks_per_lay_8strand": (32, "distributed; 10 if concentrated in 1-2 strands", "asme_a17_6"),
    "rope_valley_breaks_per_lay": (1, "more than one = discard", "asme_a17_6"),
    "rope_constructional_stretch": ((0.0045, 0.0100), "fraction of length, fibre-core 6x19 / 8x19", "rope_stretch"),
    "rope_E_fibre_core": ((7.0e10, 1.0e11), "Pa; rises ~20 % in service as the rope beds in", "rope_stretch"),
    "brake_air_gap": ((0.5, 0.7, 0.8), "mm: nominal range and max after wear", "ziehl_abegg"),
    "brake_lining_min": (3.0, "mm remaining", "ziehl_abegg"),
    "brake_lift_time_max": (0.5, "s from energising to released (test limit)", "brake_test"),
    "brake_pickup_voltage_max": (0.80, "fraction of rated coil voltage that must lift it", "brake_test"),
    "gear_backlash_max": (3.0, "mm at r = 260 mm on the sheave (2.2 mm with heavy pitting)", "ziehl_abegg"),
    "gearbox_housing_temp_max": (80.0, "degC", "ziehl_abegg"),
    "gear_oil_change": ((3, 6), "years: first change, then every", "ziehl_abegg"),
    "motor_vibration_zones_rigid": ((1.4, 2.8, 4.5), "mm/s rms: A/B, B/C, C/D", "iso20816"),
    "car_horizontal_vibration_max": (0.025, "g peak-to-peak, industry practice", "ride"),
}


def fault_weights(include_unknown=False):
    """Relative probability of each simulated fault, from the Hangzhou shares (None skipped)."""
    w = {k: v for k, v in SIM_FAULT_SHARE.items() if v is not None}
    s = sum(w.values())
    return {k: v / s for k, v in w.items()}


def draw_fleet(n_elevators, years=1.0, seed=0):
    """Draw how many interventions each elevator gets and which simulated fault each is.

    Interventions are Poisson with the real rate; each one is a simulated fault with the
    probability its share gives, or 'other' (not modelled) for the rest."""
    rng = np.random.default_rng(seed)
    keys = [k for k, v in SIM_FAULT_SHARE.items() if v is not None]
    p = np.array([SIM_FAULT_SHARE[k] for k in keys])
    keys.append("other"); p = np.append(p, 1 - p.sum())
    out = []
    for e in range(n_elevators):
        n = rng.poisson(INTERVENTIONS_PER_ELEVATOR_YEAR * years)
        out.append(list(rng.choice(keys, size=n, p=p)))
    return out
