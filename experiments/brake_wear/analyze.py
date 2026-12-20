"""Score the brake study: learn the healthy brake from baseline trips, then follow each
scenario day by day and find when the kit raises an alarm versus when the brake became unsafe.

    python experiments/brake_wear/analyze.py
"""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from elevsim import brake_wear as BW                   # noqa: E402
from elevsim.brake_features import NAMES               # noqa: E402

FEATS = {"two_speed": NAMES, "vvvf": [n for n in NAMES if n not in ("stop_dec", "stop_t")]}
MODE_LABEL = {"two_speed": "Máquina de dos velocidades (el freno frena)", "vvvf": "Máquina con variador (el freno solo sostiene)"}
LABEL = {"lift_t": "tiempo de apertura", "dip": "pozo de corriente al abrir", "i_hold": "corriente de bobina",
         "drop_t": "tiempo de cierre (golpe)", "click": "golpe de cierre", "rub": "vibración en marcha",
         "i_run": "corriente del motor", "stop_dec": "desaceleración al frenar", "stop_t": "duración de la frenada",
         "creep": "movimiento después de parar"}


# smallest spread worth trusting for each feature: sensor resolution plus what changes day to day
# in a real machine room (coil temperature moves the coil current and lift time by ~10 %)
FLOOR = {"lift_t": 0.012, "dip": 0.01, "i_hold": 0.03, "drop_t": 0.008, "click": 1.0, "rub": 0.02,
         "i_run": 0.3, "stop_dec": 0.12, "stop_t": 0.01, "creep": 0.03}


def design(T):
    L = np.array([t["load"] for t in T]) / 450.0
    U = np.array([1.0 if t["up"] else 0.0 for t in T])
    return np.column_stack([np.ones_like(L), L, U, U * L])


def fit(base, feats):
    X = design(base)
    model = {}
    for f in feats:
        y = np.array([t[f] for t in base])
        c, *_ = np.linalg.lstsq(X, y, rcond=None)
        r = y - X @ c
        s = max(1.4826 * np.median(np.abs(r - np.median(r))), FLOOR[f])
        model[f] = (c, s)
    return model


def zscores(model, T):
    X = design(T)
    return {f: (np.array([t[f] for t in T]) - X @ c) / s for f, (c, s) in model.items()}


def day_score(Z, idx):
    """Per feature, the median z of the day's trips; the day's score is the largest of them."""
    zf = {f: float(np.median(z[idx])) for f, z in Z.items()}
    k = max(zf, key=lambda f: abs(zf[f]))
    return abs(zf[k]), k


def unsafe_day(scen, days, trips):
    """First day the brake no longer meets the model's safety criteria (interpolated for the
    parameters that change linearly; first sampled day for a brake that does not apply)."""
    D = BW.SCENARIOS[scen]["days"]
    grid = np.linspace(0, D, 2001)
    if scen in ("lining_wear", "oil", "spring"):
        # holding capacity from the plant formula
        from elevsim.plant_elevator import ElevatorPlant as P
        caps = []
        for d in grid:
            f = {**dict(brake_wear=0.0, brake_mu=1.0, brake_spring=1.0), **BW.SCENARIOS[scen]["params"](d)}
            Fs = f["brake_spring"] * (P.B_FS - P.B_KS * f["brake_wear"])
            caps.append(2 * P.B_MU * f["brake_mu"] * max(Fs, 0) * 0.16 * 45.0)
        bad = np.flatnonzero(np.array(caps) < BW.HOLD_125)
        return float(grid[bad[0]]) if len(bad) else None
    bad = sorted({t["day"] for t in trips if not t["truth"]["closed"]})
    return bad[0] if bad else None


def main():
    T = json.load(open(os.path.join(HERE, "trips.json")))
    summary = {}
    for mode in ("two_speed", "vvvf"):
        feats = FEATS[mode]
        base = sorted([t for t in T if t["mode"] == mode and t["scen"] is None], key=lambda t: (t["seed"], t["load"]))
        fit_set, hold = base[: int(len(base) * 2 / 3)], base[int(len(base) * 2 / 3):]
        model = fit(fit_set, feats)
        Zh = zscores(model, hold)
        rng = np.random.default_rng(0)
        boot = [day_score(Zh, rng.choice(len(hold), 8))[0] for _ in range(4000)]
        thr = float(np.quantile(boot, 0.999))
        # a busy building makes ~100 trips a day: the day's medians get tighter. Estimated by
        # resampling the held-out healthy trips (an estimate: it cannot add variety they lack)
        boot100 = [day_score(Zh, rng.choice(len(hold), 100))[0] for _ in range(4000)]
        thr100 = float(np.quantile(boot100, 0.999)) * 1.5          # margin for that missing variety
        summary[mode] = dict(threshold=thr, threshold_100=thr100, scenarios={})
        fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
        for ax, scen in zip(axes.flat, BW.SCENARIOS):
            S = [t for t in T if t["mode"] == mode and t["scen"] == scen]
            days = sorted({t["day"] for t in S})
            Z = zscores(model, S)
            dmed, drv = [], []
            for d in days:
                idx = np.array([i for i, t in enumerate(S) if t["day"] == d])
                v, k = day_score(Z, idx)
                dmed.append(v); drv.append(k)
            alarm = next((d for d, m in zip(days, dmed) if m > thr), None)
            alarm100 = next((d for d, m in zip(days, dmed) if m > thr100), None)
            unsafe = unsafe_day(scen, days, S)
            first_alarm_driver = drv[days.index(alarm)] if alarm is not None else None
            summary[mode]["scenarios"][scen] = dict(days=days, day_score=dmed, alarm_day=alarm, alarm_day_100=alarm100, unsafe_day=unsafe,
                                                    driver=first_alarm_driver, drivers=drv,
                                                    level_mm=[float(np.mean([abs(t["truth"]["level_mm"]) for t in S if t["day"] == d])) for d in days])
            ax.plot(days, dmed, "o-", color="#2a6f97", label="puntaje diario del kit")
            ax.axhline(thr, color="#888", ls="--", lw=1, label="umbral con 8 viajes/día (simulado)")
            ax.axhline(thr100, color="#888", ls=":", lw=1, label="umbral con ~100 viajes/día (estimado)")
            if unsafe is not None:
                ax.axvline(unsafe, color="#c0392b", lw=1.5, label="freno inseguro")
            if alarm is not None:
                ax.axvline(alarm, color="#e0a800", lw=1.5, label="aviso del kit")
            ax.set_yscale("log"); ax.set_title(BW.SCENARIOS[scen]["label"], fontsize=10)
            ax.set_xlabel("días desde el último ajuste"); ax.set_ylabel("puntaje (z)")
            ax.grid(alpha=.3)
        axes.flat[0].legend(fontsize=8, loc="upper left")
        fig.suptitle(MODE_LABEL[mode]); fig.tight_layout()
        fig.savefig(os.path.join(HERE, f"timeline_{mode}.png"), dpi=130); plt.close(fig)
    json.dump(summary, open(os.path.join(HERE, "summary.json"), "w"), indent=1)
    for mode, m in summary.items():
        print(mode, "threshold", round(m["threshold"], 2), round(m["threshold_100"], 2))
        for k, v in m["scenarios"].items():
            print(f"  {k:12s} alarm {v['alarm_day']} / {v['alarm_day_100']}  unsafe {v['unsafe_day']}  by {v['driver']}  scores {[round(x,1) for x in v['day_score']]}")


if __name__ == "__main__":
    main()
