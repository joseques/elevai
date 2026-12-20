"""Where along the hoistway a knock happens, from what the kit records on a trip.

The kit has no position sensor. It knows the floor height, the start and end floors (controller
tap) and gets a door-zone pulse at every floor the car passes. Between two pulses the car moves
at nearly constant speed, so the car's height is interpolated in time. Each knock on the car
accelerometer is then mapped to the two places it can come from: the upper guide shoes (3.12 m
above the car floor) or the lower ones (0.42 m below). A real joint collects votes from both
shoes on every pass; everything else scatters."""
import numpy as np
from .sim_full import COL, DT
from .plant_elevator import ElevatorPlant

FH = 3.2


def car_height(K, origin, dest):
    """Estimated car floor height for each sample of the travel part, or None."""
    z = K[:, COL["door_zone"]] > 0.5
    t = np.arange(len(K)) * DT
    starts = np.flatnonzero(np.diff(z.astype(int)) == 1) + 1
    ends = np.flatnonzero(np.diff(z.astype(int)) == -1) + 1
    d = 1 if dest > origin else -1
    at, ay = [], []
    if z[0] and len(ends):                         # leaving the origin floor's zone: 3 cm from its sill
        at.append(ends[0] * DT); ay.append(origin * FH + d * 0.03)
    # one anchor per floor reached: centre of each door-zone pulse (the last one may stay open)
    floor = origin
    for s_ in starts:
        e = ends[ends > s_]
        e = e[0] if len(e) else len(z)
        floor += d
        at.append(0.5 * (s_ + e) * DT); ay.append(floor * FH)
    if len(at) < 2:
        return None
    at, ay = np.array(at), np.array(ay)
    return np.interp(t, at, ay, left=np.nan, right=np.nan)


def knocks(K, n_travel, origin, dest, thr=0.35):
    """Heights where a guide shoe could have hit something on this trip: list of (y_top, y_bottom)."""
    T = K[:n_travel]
    y = car_height(T, origin, dest)
    if y is None:
        return []
    a = T[:, COL["acc_car"]]
    hp = a - np.convolve(a, np.ones(15) / 15, mode="same")
    env = np.convolve(np.abs(hp), np.ones(20) / 20, mode="same")
    out, last = [], -10**9
    for i in np.flatnonzero(env > thr):
        if i - last > 200 and not np.isnan(y[i]):
            j = i + int(np.argmax(env[i:i + 60]))
            out.append(tuple(y[i] + off for off in ElevatorPlant.GUIDE_OFFSETS))
            last = i
    return out


def vote_map(knock_list, y_max, step=0.05, sigma=0.08):
    """Votes per height, each knock spread over +-sigma so a joint's votes do not split between bins."""
    grid = np.arange(-0.6, y_max + 3.2, step)
    h = np.zeros(len(grid))
    for pair in knock_list:
        for yy in pair:
            h += np.exp(-0.5 * ((grid - yy) / sigma) ** 2)
    return grid, h
