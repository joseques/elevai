"""Brake features from what the kit records on one trip: the brake-release tap, a clamp on the
brake coil wire, the base unit's accelerometer on the bedplate, the car accelerometer and the
hoist-motor clamp. No ground truth is used here."""
import numpy as np
from .sim_full import COL

DT = 1e-3
NAMES = ["lift_t", "dip", "i_hold", "drop_t", "click", "rub", "i_run", "stop_dec", "stop_t", "creep"]


def _smooth(x, w):
    return np.convolve(x, np.ones(w) / w, mode="same")


def brake_features(K):
    br = K[:, COL["brake_release"]] > 0.5
    on = np.flatnonzero(np.diff(br.astype(int)) == 1)
    off = np.flatnonzero(np.diff(br.astype(int)) == -1)
    if not len(on) or not len(off):
        return None
    a, b = on[0] + 1, off[-1] + 1
    ib = _smooth(K[:, COL["i_brake"]], 31)
    # lift: the coil current rises, then dips while the plunger moves (the inductance jumps); the
    # peak before the dip is when the brake starts to open. A real dip is a clear local maximum.
    seg = ib[a:a + 900]
    lift_t, dip = 0.9, 0.0                        # no dip: the plunger never moved
    for k in range(40, len(seg) - 150):
        if seg[k] > 0.2 and seg[k] >= seg[k - 40:k + 40].max():
            drop = seg[k] - seg[k:k + 150].min()
            if drop > 0.006:
                lift_t, dip = k * DT, float(drop)
                break
    i_hold = float(np.median(ib[a + 900:b])) if b - a > 1000 else float(ib[b - 1])
    # drop: the click of the linings on the drum, after the release signal goes off
    amr = K[:, COL["acc_mr"]]
    w = np.abs(amr[b:b + 700])
    thr = 0.6
    hit = np.flatnonzero(w > thr)
    drop_t = hit[0] * DT if len(hit) else 0.7
    click = float(w[hit[0]:hit[0] + 40].max()) if len(hit) else 0.0
    mid = slice(a + int(0.4 * (b - a)), a + int(0.7 * (b - a)))
    rub = float(np.sqrt(np.mean(amr[mid] ** 2)))
    i_run = float(np.mean(K[mid, COL["i_hoist"]]))
    # stop: car deceleration after the drop, how long the car took to stand still, creep afterwards
    acc = _smooth(K[:, COL["acc_car"]], 25)
    up = K[a, COL["dir_up"]] > 0.5
    sgn = -1.0 if up else 1.0                       # deceleration sign for this direction
    st = acc[b:b + 700] * sgn
    stop_dec = float(st.max())
    still = np.flatnonzero(np.abs(acc[b + 50:b + 700]) < 0.05)
    stop_t = (50 + still[0]) * DT if len(still) else 0.7
    tail = K[-250:, COL["acc_car"]]
    creep = float(np.sqrt(np.mean(tail ** 2)))
    return dict(lift_t=lift_t, dip=dip, i_hold=i_hold, drop_t=drop_t, click=click, rub=rub, i_run=i_run,
                stop_dec=stop_dec, stop_t=stop_t, creep=creep,
                load=float(K[a, COL["load_kg"]]), up=bool(up))
