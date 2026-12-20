"""Export the Chrono model for the web viewer: every body's visual shapes once (scene.json) and,
per scenario, the pose of every moving body at 100 Hz plus the kit's signals (trip_<key>.json).

The viewer does no physics and no kinematics of its own: it places each body where Chrono put it.
Only the ropes are drawn between the attachment points of the bodies they connect.

usage: python export_scene.py <out_dir>
"""
import json, os, shutil, sys
import numpy as np
from elevsim.sim_full import Run, COL
from elevsim import geometry as GEO

SC = [("healthy", "Sano", None, 0), ("guide_wear", "Guiadores gastados", "guide_wear", 0.6),
      ("brake_drag", "Freno que roza", "brake_drag", 0.6), ("motor_bearing", "Rodamiento del motor", "motor_bearing", 0.6),
      ("rope_wear", "Cables gastados", "rope_wear", 0.6), ("roller_wear", "Rodillos de puerta gastados", "roller_wear", 0.6),
      ("belt_slack", "Correa de puerta floja", "belt_slack", 0.6), ("hanger_misalign", "Colgador desalineado", "hanger_misalign", 0.6),
      ("dirty_sill", "Umbral sucio (piso 3)", "dirty_sill", 0.6), ("weak_closer", "Cerrador débil (piso 3)", "weak_closer", 0.6),
      ("brake_oil", "Aceite en el tambor del freno", "brake_oil", 0.8), ("brake_lining", "Cintas de freno gastadas", "brake_lining", 0.8),
      ("brake_stick", "Pernos del freno trabados", "brake_stick", 0.8), ("brake_spring", "Resorte del freno débil", "brake_spring", 0.8),
      ("rail_joint", "Junta de riel desalineada (11 m)", "rail_joint", 0.8)]
# which damage drawing (elevsim/damage.py, rec["dmg"]) belongs to each scenario
DMG = {"guide_wear": "guide_wear", "roller_wear": "roller_wear", "dirty_sill": "dirty_sill", "brake_oil": "brake_mu",
       "brake_lining": "brake_wear", "brake_stick": "brake_stick", "brake_spring": "brake_spring", "rail_joint": "rail_step"}
WIRES = ("dir_up", "dir_down", "brake_release", "door_zone", "cmd_open", "cmd_close", "door_opened", "door_closed", "light_curtain")
RATE = 100


def geo_dict():
    """Every layout constant of elevsim.geometry (numbers and points), for the viewer's ropes and cameras."""
    return {k: v for k, v in vars(GEO).items() if k.isupper() and isinstance(v, (int, float, tuple))}


def lid_dict(p):
    """Boxes that open: lid body, hinge axis and open angle, so the viewer can swing them like Chrono does."""
    return {k: dict(body=L["body"].GetName(), axis=L["axis"], angle=round(L["angle"], 4), label=L["label"], parent=L["parent"])
            for k, L in p.lids.items()}


def terminal_list():
    from elevsim.wiring import TERMINALS
    return [dict(t=t, what=w, kit=k) for t, w, _, k in TERMINALS]


def record(run, dest):
    """Run one trip and keep every 10th physics step (1 ms steps -> 100 Hz)."""
    p = run.plant
    frames = []
    orig = p.step

    def step(*a):
        orig(*a)
        if len(frames_count) % 10 == 0:
            frames.append((p.sys.GetChTime(), p.poses(), p.T_car, p.T_cw, min(p.brake_gap)))
        frames_count.append(1)
    frames_count = []
    p.step = step
    rec = run.trip(dest=dest)
    p.step = orig
    return rec, frames


def compress(series):
    """Per component: a single number if it never changes (after rounding), else the full list."""
    arr = np.array(series)
    out = []
    for j in range(arr.shape[1]):
        col = np.round(arr[:, j], 5 if j >= 3 else 4)
        out.append(float(col[0]) if np.all(col == col[0]) else col.tolist())
    return out


def copy_meshes(out_dir):
    """CAD meshes for the viewer, as .txt: the page server refuses the .obj media type."""
    src = os.path.join(GEO.MESH_ROOT, "meshes")
    dst = os.path.join(out_dir, "meshes")
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(src):
        if f.endswith(".obj"):
            shutil.copyfile(os.path.join(src, f), os.path.join(dst, f[:-4] + ".txt"))


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    index = []
    scene = None
    for key, label, fault, sev in SC:
        run = Run(fault=fault, severity=sev, seed=31, trace=True)
        run._set_load(150.0)
        if scene is None:
            p = run.plant
            scene = dict(
                bodies={name: dict(start=[round(v, 4) for v in (b.GetPos().x, b.GetPos().y, b.GetPos().z)],
                                   shapes=p.vis.shapes.get(name, []))
                        for name, b in p.bodies.items()},
                struct=sorted(GEO.STRUCT),
                colors={k: "#%02x%02x%02x" % tuple(int(round(c * 255)) for c in v) for k, v in GEO.COL.items()},
                geo=geo_dict(),
                wires=WIRES, rate=RATE, lids=lid_dict(p), terminals=terminal_list())
        # this scenario's visible damage: only its plant draws it, so collect it into the shared scene
        dk = DMG.get(key)
        if dk:
            for name, shapes in run.plant.vis.shapes.items():
                if name in scene["bodies"]:
                    scene["bodies"][name]["shapes"].extend(r for r in shapes if r.get("dmg") == dk)
        rec, frames = record(run, 3)
        K, tr = rec["kit"], rec["trace"]
        t0 = frames[0][0]
        names = [n for n in frames[0][1]]
        poses = {n: compress([f[1][n] for f in frames]) for n in names}
        hp = lambda a: a - np.convolve(a, np.ones(25) / 25, mode="same")
        ac, ad = hp(K[:, COL["acc_car"]]), hp(K[:, COL["acc_door"]])
        rows = []
        for k, f in enumerate(frames):
            i = min(k * 10, len(K) - 1)
            t, cy, cv, dx, dv, Tc, Tw, tq, ih, idr = tr[i]
            rows.append([round(f[0] - t0, 2), round(cy, 4), round(cv, 3), round(dx, 4), round(float(K[i, COL["i_hoist"]]), 2),
                         round(float(K[i, COL["i_door"]]), 3), round(float(np.abs(ac[i:i + 10]).max()), 3),
                         round(float(np.abs(ad[i:i + 10]).max()), 3), round(Tc), round(Tw), round(f[4] * 1000, 2),
                         *[int(K[i, COL[w]]) for w in WIRES]])
        land = poses.get("landing3", [0])[0]
        lmax = max(land) if isinstance(land, list) else land
        out = dict(key=key, label=label, severity=sev, travel_end=round(rec["travel_steps"] / 1000, 2),
                   level_mm=round(rec["level_err"] * 1000, 1), rows=rows, poses=poses)
        fn = f"trip_{key}.json"
        json.dump(out, open(os.path.join(out_dir, fn), "w"), separators=(",", ":"))
        index.append(dict(key=key, label=label, severity=sev, file=fn, level_mm=out["level_mm"], dmg=DMG.get(key)))
        print(key, len(rows), "frames, level", out["level_mm"], "mm, landing door 3 max", round(lmax, 3), "m",
              os.path.getsize(os.path.join(out_dir, fn)) // 1024, "KB", flush=True)
    copy_meshes(out_dir)   # after every plant: detail_hw and damage write their meshes while they build
    scene["scenarios"] = index
    # where the kit located the rail-joint knocks (experiments/rail_joint), for the viewer's marker
    rj = os.path.join(os.path.dirname(os.path.abspath(__file__)), "experiments", "rail_joint", "result.json")
    if os.path.exists(rj):
        R = json.load(open(rj))
        scene["located"] = dict(rail_joint=dict(y=round(R["joint_found"], 2), trips=R["trips"]))
    scene["cols"] = ["t", "car_y", "car_v", "door_x", "i_hoist", "i_door", "acc_car", "acc_door", "T_car", "T_cw", "brake_gap_mm", *WIRES]
    json.dump(scene, open(os.path.join(out_dir, "scene.json"), "w"), separators=(",", ":"))
    print("scene", os.path.getsize(os.path.join(out_dir, "scene.json")) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
