"""One full trip (floor 0 -> 3, then the door cycle) per scenario, for the 3D viewer, at 100 Hz."""
import json, sys, numpy as np
from elevsim.sim_full import Run, COL

SC = [("healthy", "Sano", None, 0), ("guide_wear", "Guiadores gastados", "guide_wear", 0.6),
      ("brake_drag", "Freno que roza", "brake_drag", 0.6), ("motor_bearing", "Rodamiento del motor", "motor_bearing", 0.6),
      ("rope_wear", "Cables gastados", "rope_wear", 0.6), ("roller_wear", "Rodillos de puerta gastados", "roller_wear", 0.6),
      ("belt_slack", "Correa de puerta floja", "belt_slack", 0.6), ("hanger_misalign", "Colgador desalineado", "hanger_misalign", 0.6),
      ("dirty_sill", "Umbral sucio (piso 3)", "dirty_sill", 0.6), ("weak_closer", "Cerrador débil (piso 3)", "weak_closer", 0.6)]
WIRES = ("dir_up", "dir_down", "brake_release", "door_zone", "cmd_open", "cmd_close", "door_opened", "door_closed", "light_curtain")
out = {"rate": 100, "floor_height": 3.2, "wires": WIRES, "scenarios": []}
for key, label, f, s in SC:
    r = Run(fault=f, severity=s, seed=31, trace=True)
    r._set_load(150.0)               # two passengers already inside
    rec = r.trip(dest=3)
    tr, K, n = rec["trace"], rec["kit"], rec["travel_steps"]
    hp = lambda a: a - np.convolve(a, np.ones(25) / 25, mode="same")
    ac, ad = hp(K[:, COL["acc_car"]]), hp(K[:, COL["acc_door"]])
    rows = []
    for i in range(0, min(len(tr), len(K)), 10):
        t, cy, cv, dx, dv, Tc, Tw, tq, ih, idr = tr[i]
        rows.append([round(t - tr[0][0], 2), round(cy, 4), round(cv, 3), round(dx, 4), round(float(K[i, COL["i_hoist"]]), 2),
                     round(float(K[i, COL["i_door"]]), 3), round(float(np.abs(ac[i:i + 10]).max()), 3), round(float(np.abs(ad[i:i + 10]).max()), 3),
                     round(Tc), round(Tw), *[int(K[i, COL[w]]) for w in WIRES]])
    out["scenarios"].append({"key": key, "label": label, "severity": s, "travel_end": round(n / 1000, 2),
                             "level_mm": round(rec["level_err"] * 1000, 1), "rows": rows})
    print(key, len(rows), round(rec["level_err"] * 1000, 1))
json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
