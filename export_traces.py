"""Exports one door cycle per scenario for the 3D viewer (200 Hz)."""
import json, sys, numpy as np
from elevsim.sim import trace_cycle
from elevsim.kit import COL

SC = [("healthy", "Sano", None, 0, False), ("nuisance", "Sano, alguien frena la puerta", None, 0, True),
      ("roller_wear", "Rodillos gastados", "roller_wear", 0.6, False), ("belt_slack", "Correa floja", "belt_slack", 0.6, False),
      ("hanger_misalign", "Colgador desalineado", "hanger_misalign", 0.6, False),
      ("dirty_sill", "Umbral sucio (piso 3)", "dirty_sill", 0.6, False), ("weak_closer", "Cerrador débil (piso 3)", "weak_closer", 0.6, False)]
STATES = ["CLOSED", "OPENING", "OPEN", "CLOSING"]
out = {"rate": 200, "states": STATES, "scenarios": []}
for key, label, f, s, nz in SC:
    r, tr, k = trace_cycle(f, s, floor=3, seed=21 if not nz else 5, nuisance=nz)
    n = min(len(tr), len(k)); step = 5
    acc = k[:, 2] - np.convolve(k[:, 2], np.ones(25) / 25, mode="same")
    rows = []
    for i in range(0, n, step):
        t, x, v, I, st, Fb = tr[i]
        w = [int(k[i, COL[c]]) for c in ("cmd_open", "cmd_close", "door_opened", "door_closed", "obstacle", "light_curtain")]
        a = float(np.abs(acc[i:i + step]).max())
        rows.append([round(t, 3), round(x, 4), round(v, 3), round(float(k[i, 1]), 3), STATES.index(st), round(Fb, 1), round(a, 3), *w])
    out["scenarios"].append({"key": key, "label": label, "severity": s, "rows": rows})
    print(key, len(rows), r["feats"]["signals"])
json.dump(out, open(sys.argv[1], "w"), separators=(",", ":"))
