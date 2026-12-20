"""Run the brake degradation study: healthy baseline trips plus trips along each scenario's
timeline, for both machine types. Writes trips.json (features + ground truth per trip).

    python experiments/brake_wear/run.py [workers]
"""
import json, os, sys, time
from multiprocessing import Pool
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from elevsim.sim_full import Run, HOIST          # noqa: E402
from elevsim.brake_features import brake_features   # noqa: E402
from elevsim import brake_wear as BW             # noqa: E402

TRIPS_PER_TASK = 4


def task(args):
    mode, scen, day, seed = args
    params = BW.SCENARIOS[scen]["params"](day) if scen else {}
    r = Run(seed=seed, visuals=False, mode=mode, extra_faults=params)
    rng = np.random.default_rng(seed + 991)
    n = int(HOIST["floors"].value)
    out = []
    for _ in range(TRIPS_PER_TASK):
        r._set_load(float(np.clip(rng.choice([0, 75, 150, 225, 300, 375, 450]) + 20 * rng.standard_normal(), 0, 470)))
        dest = int(rng.integers(n))
        while dest == r.floor:
            dest = int(rng.integers(n))
        p = r.plant
        e0 = p.brake_energy
        rec = r.trip(dest=dest, doors=False)
        f = brake_features(rec["kit"])
        if f is None:
            continue
        f = {k: (float(v) if not isinstance(v, bool) else v) for k, v in f.items()}
        out.append(dict(mode=mode, scen=scen, day=day, seed=seed, **f,
                        truth=dict(cap=p.brake_capacity(), closed=bool(p.brake_on), e_trip=p.brake_energy - e0,
                                   level_mm=1000 * rec["level_err"], **params)))
    return out


def main(workers=4):
    jobs = []
    for mode in ("two_speed", "vvvf"):
        for s in range(14):                                   # baseline: 56 healthy trips per machine
            jobs.append((mode, None, 0.0, 1000 + s))
        for scen in BW.SCENARIOS:
            for i, day in enumerate(BW.sample_days(scen)):
                for s in range(2):
                    jobs.append((mode, scen, day, 5000 + 100 * i + s))
    t0 = time.time()
    res = []
    with Pool(workers) as pool:
        for k, out in enumerate(pool.imap_unordered(task, jobs)):
            res.extend(out)
            if k % 10 == 0:
                print(f"{k + 1}/{len(jobs)} tasks, {time.time() - t0:.0f} s", flush=True)
    json.dump(res, open(os.path.join(HERE, "trips.json"), "w"))
    print(len(res), "trips", round(time.time() - t0), "s")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
