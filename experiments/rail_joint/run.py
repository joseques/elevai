"""Locate a stepped rail joint from the kit's car accelerometer and door-zone pulses only.

    python experiments/rail_joint/run.py
"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from elevsim.sim_full import Run, HOIST      # noqa: E402
from elevsim import locate as LOC, faults as F   # noqa: E402

N_FLOORS = int(HOIST["floors"].value)


def task(args):
    fault, sev, seed = args
    r = Run(fault=fault, severity=sev, seed=seed, visuals=False)
    rng = np.random.default_rng(seed + 7)
    out = []
    for _ in range(5):
        r._set_load(float(rng.choice([0, 150, 300, 450])))
        dest = int(rng.integers(N_FLOORS))
        while dest == r.floor:
            dest = int(rng.integers(N_FLOORS))
        o = r.floor
        rec = r.trip(dest=dest, doors=False)
        out.append(dict(origin=o, dest=dest, knocks=LOC.knocks(rec["kit"], rec["travel_steps"], o, dest)))
    return out


def main():
    jobs = [("rail_joint", 0.6, 300 + s) for s in range(8)] + [(None, 0.0, 400 + s) for s in range(8)]
    with Pool(4) as pool:
        res = pool.map(task, jobs)
    faulty = [t for r in res[:8] for t in r]
    healthy = [t for r in res[8:] for t in r]
    ymax = (N_FLOORS - 1) * LOC.FH
    c, hf = LOC.vote_map([k for t in faulty for k in t["knocks"]], ymax)
    _, hh = LOC.vote_map([k for t in healthy for k in t["knocks"]], ymax)
    k = int(np.argmax(hf))
    passes = sum(1 for t in faulty if min(t["origin"], t["dest"]) * LOC.FH - 0.5 < F.RAIL_JOINT_Y < max(t["origin"], t["dest"]) * LOC.FH + 3.6)
    res_json = dict(joint_true=F.RAIL_JOINT_Y, joint_found=float(c[k]), votes=float(hf[k]), trips=len(faulty),
                    healthy_max_votes=float(hh.max()), passes_over_joint=passes,
                    centers=c.round(2).tolist(), votes_faulty=hf.tolist(), votes_healthy=hh.tolist())
    json.dump(res_json, open(os.path.join(HERE, "result.json"), "w"))
    fig, ax = plt.subplots(figsize=(4.2, 7))
    ax.fill_betweenx(c, 0, hh, color="#bbb", label="ascensor sano")
    ax.fill_betweenx(c, 0, hf, color="#2a6f97", alpha=.85, label="junta desalineada")
    ax.annotate("sombra: el otro juego\nde guías (3,54 m)", (hf[np.argmin(abs(c - (F.RAIL_JOINT_Y - 3.54)))], F.RAIL_JOINT_Y - 3.54),
                xytext=(5.5, F.RAIL_JOINT_Y - 6.0), fontsize=7, color="#555", arrowprops=dict(arrowstyle="-", color="#999"))
    ax.axhline(F.RAIL_JOINT_Y, color="#c0392b", lw=1, ls="--", label=f"junta real ({F.RAIL_JOINT_Y:.1f} m)")
    for f in range(N_FLOORS):
        ax.axhline(f * LOC.FH, color="#ddd", lw=.6); ax.text(ax.get_xlim()[1] if False else 0.2, f * LOC.FH + 0.05, f"piso {f}", fontsize=7, color="#666")
    ax.set_xlabel("votos de golpes en esa altura"); ax.set_ylabel("altura en el hueco (m)")
    ax.set_title("Dónde golpea la cabina", fontsize=10); ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout(); fig.savefig(os.path.join(HERE, "mapa_hueco.png"), dpi=130)
    print({k: v for k, v in res_json.items() if not isinstance(v, list)})


if __name__ == "__main__":
    main()
