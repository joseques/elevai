"""Watch the elevator live in Chrono's own 3D window (VSG, on the GPU), with the same model the experiments use.

The car makes trips between random floors with the drive, the SIDOOR controller and the kit running;
every frame is what Chrono is computing right now. Ropes are drawn as tubes that follow their true path
over each sheave, from the positions Chrono computed.

Windows: run_live_chrono.bat [args]   (activates the "chrono" conda env), or from an activated env:
    python live_chrono.py                          # healthy
    python live_chrono.py brake_drag 0.6           # with a fault and its severity
    python live_chrono.py --xray 0.25              # building see-through (0..1 opacity)
    python live_chrono.py --slice x:1.85           # cut away the building beyond a plane (x:VAL, z:VAL; none)
    python live_chrono.py --cam machine            # start view: car (follows), machine, pit, building
    python live_chrono.py --shot captures/a.png --shot-after 8    # save a screenshot after 8 s of simulation
    python live_chrono.py --irr                    # Irrlicht window instead of VSG

Mouse: left drag orbits, right drag pans, wheel zooms. Close the window to stop.
"""
import argparse, os, sys, time

# Conda puts the VSG/SDL3/Vulkan DLLs in Library\bin; started without "conda activate" Windows does not find them.
if os.name == "nt":
    for d in ("Library\\bin", "Library\\mingw-w64\\bin", "Library\\usr\\bin", ""):
        p = os.path.join(sys.prefix, d)
        if os.path.isdir(p):
            os.add_dll_directory(p)
            os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")

import pychrono as chrono
from elevsim import geometry as GEO

ap = argparse.ArgumentParser()
ap.add_argument("fault", nargs="?")
ap.add_argument("severity", nargs="?", type=float, default=0.6)
ap.add_argument("--xray", type=float, default=1.0, help="building opacity, 1 = solid")
ap.add_argument("--slice", default="x:1.78", help="cut the building at axis:value and drop the side beyond it (x:1.85; -x:-1.0 drops the side below; none)")
ap.add_argument("--cam", default="car", choices=["car", "machine", "pit", "building"])
ap.add_argument("--shot", help="save a screenshot to this path")
ap.add_argument("--shot-after", type=float, default=6.0, help="simulated seconds before the screenshot")
ap.add_argument("--quit-after-shot", action="store_true")
ap.add_argument("--irr", action="store_true", help="use the Irrlicht window instead of VSG")
ap.add_argument("--no-shadows", action="store_true")
args = ap.parse_args()

GEO.VIEW["xray"] = max(0.0, min(1.0, args.xray))
if args.slice and args.slice.lower() != "none":
    ax, val = args.slice.split(":")
    side = -1 if ax.strip().startswith("-") else 1
    GEO.VIEW["slice"] = (ax.strip().lstrip("+-").lower(), float(val), side)

from elevsim.sim_full import Run
from elevsim.ropes import Ropes

run = Run(fault=args.fault, severity=args.severity, seed=5)
p = run.plant
V = chrono.ChVector3d
ropes = Ropes(p)

CAMS = {   # (eye, target); "car" follows the car
    "car": (V(7.5, 4.0, 2.6), V(0.4, 1.4, 0.1)),
    "machine": (V(4.6, GEO.MR + 2.2, 1.6), V(0.4, GEO.MR + 0.8, -0.3)),
    "pit": (V(4.6, GEO.PIT + 1.9, 1.6), V(0.4, GEO.PIT + 0.4, -0.2)),
    "building": (V(26, GEO.TOP / 2 + 2, 8), V(0.4, GEO.TOP / 2, -0.1)),
}
eye, target = CAMS[args.cam]
title = "ElevAI · ascensor en Chrono" + (f" · {args.fault} {args.severity}" if args.fault else "")


def make_vsg():
    import pychrono.vsg3d as chronovsg
    vis = chronovsg.ChVisualSystemVSG()
    vis.AttachSystem(p.sys)
    vis.SetWindowTitle(title)
    vis.SetWindowSize(1600, 950)
    vis.SetCameraVertical(chrono.CameraVerticalDir_Y)
    vis.AddCamera(eye, target)
    vis.SetLightDirection(1.1, 0.8)
    vis.SetLightIntensity(1.0)
    vis.SetBackgroundColor(chrono.ChColor(0.80, 0.83, 0.86))
    if not args.no_shadows:
        vis.EnableShadows()
    vis.Initialize()
    return vis


def make_irr():
    import pychrono.irrlicht as chronoirr
    vis = chronoirr.ChVisualSystemIrrlicht()
    vis.AttachSystem(p.sys)
    vis.SetWindowSize(1600, 950)
    vis.SetWindowTitle(title)
    vis.SetCameraVertical(chrono.CameraVerticalDir_Y)
    vis.Initialize()
    vis.AddSkyBox()
    vis.AddCamera(eye, target)
    vis.AddTypicalLights()
    return vis


vis, backend = None, "irrlicht"
if not args.irr:
    try:
        vis, backend = make_vsg(), "vsg"
    except Exception as e:                       # VSG import or window/Vulkan start-up failed
        print(f"VSG no arrancó ({e}); uso Irrlicht")
if vis is None:
    vis = make_irr()
print(f"ventana: {backend}")

FPS = 60
steps_per_frame = max(1, int(round(1 / (FPS * p.dt))))
count = [0]
wall0, sim0 = time.time(), p.sys.GetChTime()
shot_done = [False]
orig = p.step


def step(*a):
    orig(*a)
    count[0] += 1
    if count[0] % steps_per_frame:
        return
    if not vis.Run():
        raise SystemExit
    ropes.update()
    if args.cam == "car" and backend == "vsg":
        vis.SetCameraTarget(V(0.4, p.car_y + 1.4, 0.1))
    vis.BeginScene(); vis.Render(); vis.EndScene()
    if args.shot and not shot_done[0] and p.sys.GetChTime() >= args.shot_after:
        os.makedirs(os.path.dirname(os.path.abspath(args.shot)), exist_ok=True)
        vis.WriteImageToFile(args.shot)
        if backend == "vsg":
            vis.Render()                          # VSG writes the image on the next frame
        shot_done[0] = True
        fps = vis.GetRenderingFPS() if backend == "vsg" else float("nan")
        print(f"captura: {args.shot}  ({fps:.0f} fps de render)")
        if args.quit_after_shot:
            raise SystemExit
    lag = (p.sys.GetChTime() - sim0) - (time.time() - wall0)    # keep it in real time
    if lag > 0:
        time.sleep(lag)


p.step = step
try:
    while True:
        rec = run.trip()
        print(f"viaje {rec['origin']} -> {rec['dest']}  nivelación {rec['level_err'] * 1000:+.1f} mm", flush=True)
        wall0, sim0 = time.time(), p.sys.GetChTime()
        time.sleep(0.3)
except SystemExit:
    pass
