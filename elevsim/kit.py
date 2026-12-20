"""The external add-on kit. It only gets: read-only taps on the controller's wires,
a clamp-on current meter and an accelerometer. No encoder, no access to the door's software."""
import numpy as np

TAPPED = ("cmd_open", "cmd_close", "door_opened", "door_closed", "obstacle", "floor", "light_curtain")


class Kit:
    def __init__(self, tap, clamp, accel):
        self.tap, self.clamp, self.accel = tap, clamp, accel
        self.rows = []

    def sample(self, t, i_true, a_door, rough):
        w = [self.tap.read(k, 0) for k in TAPPED]
        self.rows.append((t, self.clamp.read(i_true), self.accel.read(a_door, rough), *w))

    def flush(self):
        arr = np.array(self.rows, dtype=float); self.rows = []
        return arr  # columns: t, I, acc, *TAPPED


COL = {k: i + 3 for i, k in enumerate(TAPPED)}


def _resample(y, n=12):
    if len(y) < 2:
        return np.zeros(n)
    return np.interp(np.linspace(0, len(y) - 1, n), np.arange(len(y)), y)


def _hp(a, w=25):
    return a - np.convolve(a, np.ones(w) / w, mode="same")


def _rising(x):
    return np.flatnonzero(np.diff(np.r_[0.0, x]) > 0.5)   # a line already high at the start counts


def features(cyc, dt=1e-3):
    """One door cycle (arrival -> doors closed again) -> feature groups."""
    I, A = cyc[:, 1], cyc[:, 2]
    co, cc, dop, dcl = (cyc[:, COL[k]] for k in ("cmd_open", "cmd_close", "door_opened", "door_closed"))
    o0 = _rising(co)[0] if len(_rising(co)) else 0
    o1 = _rising(dop)[0] if len(_rising(dop)) else len(cyc) - 1
    c0s = _rising(cc); c0 = c0s[-1] if len(c0s) else o1
    reopen = max(len(_rising(dop)) - 1, 0)
    obst = len(_rising(cyc[:, COL["obstacle"]]))
    closed_idx = np.flatnonzero(dcl[c0:] > 0.5)
    timeout = len(closed_idx) == 0
    c1 = c0 + (closed_idx[0] if not timeout else len(cyc) - 1 - c0)
    # opening/closing segments (last close only, so a reopen does not shift the profile)
    Io, Ic = I[o0:o1], I[c0:c1]
    Ao, Ac = _hp(A)[o0:o1], _hp(A)[c0:c1]
    hold = I[c1:c1 + 300].mean() if c1 + 50 < len(I) else 0.0
    rms = lambda x: float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    kurt = lambda x: float(np.mean(x ** 4) / (np.mean(x ** 2) ** 2 + 1e-12)) if len(x) else 0.0
    prof = lambda x, n=12: np.array([rms(s) for s in np.array_split(x, n)]) if len(x) >= n else np.zeros(n)
    return {
        "signals": np.array([(o1 - o0) * dt, (c1 - c0) * dt]),   # interruptions are handled as nuisance, not scored
        "events": dict(reopen=reopen, obstacle=obst, timeout=bool(timeout)),
        "current": np.r_[_resample(Io), _resample(Ic), hold, np.sum(Io ** 2) * dt, np.sum(Ic ** 2) * dt],
        "vibration": np.r_[rms(Ao), rms(Ac), kurt(Ao), kurt(Ac), np.abs(Ac).max() if len(Ac) else 0, prof(Ac)],
        "nuisance": bool(reopen or obst),
    }
