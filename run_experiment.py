"""Healthy baseline + each fault at three severities; compares single-sensor vs fused detection."""
import json, sys, os, pickle, numpy as np
from multiprocessing import Pool
from sklearn.covariance import LedoitWolf
from sklearn.metrics import roc_auc_score
from elevsim.sim import run
from elevsim.faults import FAULTS

FLOOR, N_TRAIN, N_TEST = 3, 300, 150
SEVS = [0.15, 0.3, 0.6]
GROUPS = ["signals", "current", "vibration"]


def job(a):
    name, sev, n, seed = a
    return (name, sev), run(n, fault=name, severity=sev, fault_floor=FLOOR, seed=seed)


def clean(cycles):
    """Cycles interrupted by people (light curtain, reversal) are logged by the kit but not scored."""
    return [c for c in cycles if not c["feats"]["nuisance"]]


def fit(cycles):
    """Per-floor model of 'normal' for each sensor group (needs the floor tap).
    70% of the healthy cycles fit the model; the other 30% set each group's alarm scale,
    so that every sensor raises about the same share of false alarms before fusing."""
    models, calib = {}, {g: [] for g in GROUPS}
    for fl in sorted({c["floor"] for c in cycles}):
        cs = clean([c for c in cycles if c["floor"] == fl])
        cut = int(len(cs) * 0.7); fit_c, cal_c = cs[:cut], cs[cut:]
        models[fl] = {}
        for g in GROUPS:
            X = np.array([c["feats"][g] for c in fit_c]); mu = X.mean(0); sd = np.maximum(X.std(0), 1e-3 * np.abs(mu) + 1e-3)
            lw = LedoitWolf().fit((X - mu) / sd)
            models[fl][g] = [mu, sd, lw, 1.0]
            calib[g] += [score(models, c, g) for c in cal_c]
    for g in GROUPS:
        q = np.percentile(calib[g], 95)
        for fl in models:
            models[fl][g][3] = q
    return models


def score(models, c, g):
    mu, sd, lw, med = models[c["floor"]][g]
    return float(lw.mahalanobis(((c["feats"][g] - mu) / sd)[None])[0] / med)


def scores(models, cs):
    out = {g: np.array([score(models, c, g) for c in cs]) for g in GROUPS}
    out["fused"] = np.max([out[g] for g in GROUPS], axis=0)   # alarm if any sensor is clearly off its own normal
    return out


if __name__ == "__main__":
    # one building; training and test are different days (usage seeds) of the same hardware
    jobs = [("healthy", 0.0, N_TRAIN, 1), ("healthy", 0.0, N_TEST, 2)]
    jobs += [(f, s, N_TEST, 3 + i) for i, (f, s) in enumerate((f, s) for f in FAULTS for s in SEVS)]
    cache = "cycles.pkl"
    if os.path.exists(cache):
        res = pickle.load(open(cache, "rb"))
    else:
        with Pool(4) as p:
            res = p.map(job, [(None if n == "healthy" else n, s, k, sd) for n, s, k, sd in jobs])
        pickle.dump(res, open(cache, "wb"))
    train, H = res[0][1], res[1][1]
    runs = {key: cyc for key, cyc in res[2:]}
    models = fit(train)
    table = {}
    for f in FAULTS:
        for s in SEVS:
            Fc = runs[(f, s)]
            if FAULTS[f]["scope"] == "landing":
                h = [c for c in H if c["floor"] == FLOOR]; fc = [c for c in Fc if c["floor"] == FLOOR]
            else:
                h, fc = H, Fc
            nz = (sum(c["feats"]["nuisance"] for c in h + fc), len(h + fc))
            h, fc = clean(h), clean(fc)
            sh, sf = scores(models, h), scores(models, fc)
            row = {}
            for g in GROUPS + ["fused"]:
                y = np.r_[np.zeros(len(h)), np.ones(len(fc))]; s_ = np.r_[sh[g], sf[g]]
                thr = np.percentile(sh[g], 95)
                row[g] = dict(auc=round(roc_auc_score(y, s_), 3), recall5=round(float((sf[g] > thr).mean()), 3))
            row["stuck"] = int(sum(c["stuck"] for c in Fc)); row["interrupted"] = nz
            table[f"{f}@{s}"] = row
            print(f"{f:16s} sev={s:<4} stuck={row['stuck']:<3} " + "  ".join(f"{g}:{row[g]['auc']:.2f}/{row[g]['recall5']:.2f}" for g in GROUPS + ["fused"]), flush=True)
    json.dump(table, open(sys.argv[1] if len(sys.argv) > 1 else "results.json", "w"), indent=1)
