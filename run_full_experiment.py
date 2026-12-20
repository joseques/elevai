"""Full-physics experiment: whole elevator in Chrono, door + hoist faults, kit-only features."""
import json, os, pickle, sys, numpy as np
from multiprocessing import Pool
from sklearn.covariance import LedoitWolf
from sklearn.metrics import roc_auc_score
from elevsim.sim_full import Run
from elevsim.features_full import trip_features
from elevsim.faults import FAULTS

FLOOR, N_TRAIN, N_TEST, N_FAULT = 3, 400, 200, 150
SEVS = [0.15, 0.3, 0.6]
SENS = ["signals", "current", "vibration"]


def job(a):
    name, sev, n, seed = a
    r = Run(fault=name, severity=sev, fault_floor=FLOOR, seed=seed, visuals=False)   # no shapes, no lids: faster
    out = []
    for _ in range(n):
        rec = r.trip()
        tf, df = trip_features(rec)
        out.append(dict(origin=rec["origin"], dest=rec["dest"], tf=tf, df=df, level_err=rec["level_err"], stuck=rec["stuck"]))
    return (name, sev), out


def ok(c):
    return c["tf"] is not None and not c["df"]["nuisance"] and not c["stuck"]


def covariates(c):
    d, L = c["tf"]["dir"], c["tf"]["load"] / 450
    return np.array([1, d, L, d * L, abs(c["dest"] - c["origin"])])


class Model:
    """Healthy reference: travel features corrected for load, direction and distance; door features per floor."""
    def fit(self, trips):
        trips = [c for c in trips if ok(c)]
        cut = int(len(trips) * 0.7); A, B = trips[:cut], trips[cut:]
        self.tr, self.dr = {}, {}
        X = np.array([covariates(c) for c in A])
        for g in SENS:
            Y = np.array([c["tf"][g] for c in A])
            W, *_ = np.linalg.lstsq(X, Y, rcond=None)
            E = Y - X @ W; mu, sd = E.mean(0), np.maximum(E.std(0), 1e-6 + 1e-3 * np.abs(Y.mean(0)))
            self.tr[g] = [W, mu, sd, LedoitWolf().fit((E - mu) / sd), 1.0]
        for fl in sorted({c["dest"] for c in A}):
            cs = [c for c in A if c["dest"] == fl]
            self.dr[fl] = {}
            for g in SENS:
                Y = np.array([c["df"][g] for c in cs]); mu = Y.mean(0); sd = np.maximum(Y.std(0), 1e-3 * np.abs(mu) + 1e-3)
                self.dr[fl][g] = [mu, sd, LedoitWolf().fit((Y - mu) / sd), 1.0]
        # calibrate each part's scale on held-out healthy trips (95th percentile -> 1.0)
        for g in SENS:
            self.tr[g][4] = np.percentile([self._t(c, g) for c in B], 95)
            q = np.percentile([self._d(c, g) for c in B], 95)
            for fl in self.dr:
                self.dr[fl][g][3] = q
        return self

    def _t(self, c, g):
        W, mu, sd, lw, q = self.tr[g]
        e = c["tf"][g] - covariates(c) @ W
        return float(lw.mahalanobis(((e - mu) / sd)[None])[0] / q)

    def _d(self, c, g):
        mu, sd, lw, q = self.dr[c["dest"]][g]
        return float(lw.mahalanobis(((c["df"][g] - mu) / sd)[None])[0] / q)

    def scores(self, trips):
        out = {g: np.array([max(self._t(c, g), self._d(c, g)) for c in trips]) for g in SENS}
        out["fused"] = np.max([out[g] for g in SENS], axis=0)
        return out


if __name__ == "__main__":
    cache = "trips_full.pkl"
    jobs = [(None, 0.0, N_TRAIN, 1), (None, 0.0, N_TEST, 2)]
    jobs += [(f, s, N_FAULT, 10 + i) for i, (f, s) in enumerate((f, s) for f in FAULTS for s in SEVS)]
    if os.path.exists(cache):
        res = pickle.load(open(cache, "rb"))
    else:
        with Pool(4) as p:
            res = p.map(job, jobs, chunksize=1)
        pickle.dump(res, open(cache, "wb"))
    train, H = res[0][1], res[1][1]
    runs = {k: v for k, v in res[2:]}
    m = Model().fit(train)
    table, n_trips = {}, sum(len(v) for _, v in res)
    lev = {"healthy_mm_p95": float(np.percentile(np.abs([c["level_err"] for c in H]) * 1000, 95))}
    for f in FAULTS:
        for s in SEVS:
            Fc = runs[(f, s)]
            if FAULTS[f]["scope"] == "landing":
                h = [c for c in H if c["dest"] == FLOOR]; fc = [c for c in Fc if c["dest"] == FLOOR]
            else:
                h, fc = H, Fc
            h, fc = [c for c in h if ok(c)], [c for c in fc if ok(c)]
            sh, sf = m.scores(h), m.scores(fc)
            row = {}
            for g in SENS + ["fused"]:
                y = np.r_[np.zeros(len(h)), np.ones(len(fc))]
                thr = np.percentile(sh[g], 95)
                row[g] = dict(auc=round(roc_auc_score(y, np.r_[sh[g], sf[g]]), 3), recall5=round(float((sf[g] > thr).mean()), 3))
            row["level_mm_p95"] = round(float(np.percentile(np.abs([c["level_err"] for c in Fc]) * 1000, 95)), 1)
            table[f"{f}@{s}"] = row
            print(f"{f:16s} sev={s:<4} lvl95={row['level_mm_p95']:<5} " + "  ".join(f"{g}:{row[g]['auc']:.2f}/{row[g]['recall5']:.2f}" for g in SENS + ["fused"]), flush=True)
    json.dump(dict(table=table, trips=n_trips, leveling=lev), open(sys.argv[1] if len(sys.argv) > 1 else "results_full.json", "w"), indent=1)
