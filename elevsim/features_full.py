"""Kit-side features for one trip of the full simulation (travel + door cycle)."""
import numpy as np
from .sim_full import COL
from .kit import features as door_features, TAPPED

DT = 1e-3


def _rms(x): return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
def _hp(a, w=25): return a - np.convolve(a, np.ones(w) / w, mode="same")


def _band(x, lo, hi, fs=1000):
    if len(x) < 256:
        return 0.0
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / fs)
    return float(np.log10(X[(f >= lo) & (f < hi)].sum() + 1e-9) - np.log10(X.sum() + 1e-9))


def travel_features(K, n_travel):
    T = K[:n_travel]
    br = T[:, COL["brake_release"]] > 0.5
    idx = np.flatnonzero(br)
    if len(idx) < 50:
        return None
    a, b = idx[0], idx[-1]
    run_I = T[a:b, COL["i_hoist"]]
    acc = _hp(T[:, COL["acc_car"]])
    run_acc = acc[a:b]
    mid = slice(a + int(0.35 * (b - a)), a + int(0.65 * (b - a)))
    zone = T[:, COL["door_zone"]]
    zi = np.flatnonzero(np.diff(zone[:b]) > 0.5)
    lev_t = (b - zi[-1]) * DT if len(zi) else 0.0
    stop = acc[b - 300:min(len(acc), b + 700)]
    prof = np.interp(np.linspace(0, len(run_I) - 1, 12), np.arange(len(run_I)), run_I)
    return {
        "signals": np.array([(b - a) * DT, lev_t]),
        "current": np.r_[prof, T[mid, COL["i_hoist"]].mean(), np.abs(run_I).max()],
        "vibration": np.r_[_rms(acc[mid]), _rms(run_acc), np.abs(stop).max() if len(stop) else 0.0, _rms(stop),
                           _band(acc[mid], 60, 100), _band(acc[mid], 5, 20)],
        "dir": 1 if T[a, COL["dir_up"]] > 0.5 else -1,
        "load": float(T[a, COL["load_kg"]]),
    }


def trip_features(rec):
    K, n = rec["kit"], rec["travel_steps"]
    tf = travel_features(K, n)
    D = K[n:]
    # door segment in the column layout the door-only kit uses: t, I, acc, *TAPPED
    cyc = np.column_stack([D[:, COL["t"]], D[:, COL["i_door"]], D[:, COL["acc_door"]]] + [D[:, COL[k]] for k in TAPPED])
    df = door_features(cyc)
    return tf, df
