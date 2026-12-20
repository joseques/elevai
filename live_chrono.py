"""Watch the elevator live in Chrono's own 3D window (VSG, on the GPU), with the same model the experiments use.

The car makes trips between random floors with the drive, the SIDOOR controller and the kit running;
every frame is what Chrono is computing right now. Ropes are drawn as tubes that follow their true path
over each sheave, from the positions Chrono computed.

A small control window ("ElevAI · controles") opens next to it: camera mode, scenario (healthy or a
fault and severity), pause, speed and live readings. PyChrono's VSG exposes no GUI or event classes to
Python, so the panel is tkinter in the same process, pumped once per rendered frame.

Windows: run_live_chrono.bat [args]   (uses the "chrono" conda env), or from that env:
    python live_chrono.py                          # healthy
    python live_chrono.py brake_drag 0.6           # with a fault and its severity
    python live_chrono.py --xray 0.25              # building see-through (0..1 opacity)
    python live_chrono.py --slice x:1.78           # cut away the building beyond a plane (none = closed building)
    python live_chrono.py --cam libre              # start camera: libre, cabina, maquina, foso, edificio, puerta
    python live_chrono.py --shot captures/a.png --shot-after 8    # save a screenshot after 8 s of simulation
    python live_chrono.py --no-panel               # without the control window
    python live_chrono.py --irr                    # Irrlicht window instead of VSG

Mouse in the 3D window: left drag orbits, right drag pans, wheel zooms. Close it to stop.
Keys in the 3D window: F first person in the machine room (again: back to free), L free camera,
C follow the car. First person: W A S D walk, Shift faster, arrows or right mouse drag to look.
"""
import argparse, os, subprocess, sys, time

# Conda puts the VSG/SDL3/Vulkan DLLs in Library\bin; started without "conda activate" Windows does not find them.
if os.name == "nt":
    for d in ("Library\\bin", "Library\\mingw-w64\\bin", "Library\\usr\\bin", ""):
        pth = os.path.join(sys.prefix, d)
        if os.path.isdir(pth):
            os.add_dll_directory(pth)
            os.environ["PATH"] = pth + os.pathsep + os.environ.get("PATH", "")
    # conda-forge's SDL2.dll is sdl2-compat: it loads SDL3.dll by name, and Windows looks for it next to
    # python.exe, not next to SDL2.dll; when it is missing there it shows "Failed loading SDL3 library".
    # Keeping copies beside python.exe makes it independent of PATH and of how the script was started.
    import shutil
    for dll in ("SDL3.dll", "SDL2.dll"):
        src, dst = os.path.join(sys.prefix, "Library", "bin", dll), os.path.join(sys.prefix, dll)
        try:
            if os.path.isfile(src) and (not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src)):
                shutil.copy2(src, dst)
        except OSError:
            pass

import pychrono as chrono
from elevsim import geometry as GEO

CAM_ALIASES = {"car": "cabina", "machine": "maquina", "pit": "foso", "building": "edificio", "free": "libre"}
ap = argparse.ArgumentParser()
ap.add_argument("fault", nargs="?")
ap.add_argument("severity", nargs="?", type=float, default=0.6)
ap.add_argument("--xray", type=float, default=1.0, help="building opacity, 1 = solid")
ap.add_argument("--slice", default="x:1.78", help="cut the building at axis:value and drop the side beyond it (x:1.78; -x:-1.0 drops the side below; none)")
ap.add_argument("--cam", default="cabina", help="libre, cabina, maquina, foso, edificio, puerta, fp (first person)")
ap.add_argument("--shot", help="save a screenshot to this path")
ap.add_argument("--shot-after", type=float, default=6.0, help="simulated seconds before the screenshot")
ap.add_argument("--quit-after-shot", action="store_true")
ap.add_argument("--speed", type=float, default=1.0)
ap.add_argument("--no-panel", action="store_true")
ap.add_argument("--irr", action="store_true", help="use the Irrlicht window instead of VSG")
ap.add_argument("--no-shadows", action="store_true")
args = ap.parse_args()
args.cam = CAM_ALIASES.get(args.cam, args.cam)

from elevsim import view_cut
_slice = None
if args.slice and args.slice.lower() != "none":
    ax, val = args.slice.split(":")
    side = -1 if ax.strip().startswith("-") else 1
    _slice = (ax.strip().lstrip("+-").lower(), float(val), side)
# the cut stops under the machine-room floor, so the room stays whole and you can walk in it
view_cut.install(xray=max(0.0, min(1.0, args.xray)), slice=_slice, keep_above=GEO.MR - 0.31)

from elevsim.sim_full import Run
from elevsim import faults as FAULTS
from elevsim.ropes import Ropes

run = Run(fault=args.fault, severity=args.severity, seed=5)
p = run.plant
V = chrono.ChVector3d
ropes = Ropes(p)
FH = GEO.FH

# live readings: the drive's hoist current and the door current, captured where the run samples them
live = dict(i_h=0.0, i_d=0.0)
_sample = run._sample


def _sample_hook(rows, i_h, i_d, tr):
    live["i_h"], live["i_d"] = i_h, i_d
    _sample(rows, i_h, i_d, tr)


run._sample = _sample_hook


def preset(name):
    """(eye, target) for a camera preset; None for modes that keep the user's camera."""
    y = p.car_y
    fy = round(y / FH) * FH
    return {
        "cabina": (V(7.5, y + 2.6, 2.6), V(0.4, y + 1.4, 0.1)),
        "maquina": (V(2.2, GEO.MR + 2.1, 1.3), V(0.4, GEO.MR + 0.6, -0.3)),
        "foso": (V(4.6, GEO.PIT + 1.9, 1.6), V(0.4, GEO.PIT + 0.4, -0.2)),
        "edificio": (V(26, GEO.TOP / 2 + 2, 8), V(0.4, GEO.TOP / 2, -0.1)),
        "puerta": (V(3.2, fy + 1.7, 3.4), V(0.4, fy + 1.1, 0.8)),
    }.get(name)


title = "ElevAI · ascensor en Chrono" + (f" · {args.fault} {args.severity}" if args.fault else " · sano")
eye, target = preset(args.cam) or preset("cabina")


def make_vsg():
    import pychrono.vsg3d as chronovsg
    vis = chronovsg.ChVisualSystemVSG()
    vis.AttachSystem(p.sys)
    vis.SetWindowTitle(title)
    vis.SetWindowSize(1600, 950)
    vis.SetWindowPosition(0, 30)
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

state = dict(mode=args.cam, paused=False, speed=args.speed, restart=None)
cam = dict(last_y=p.car_y, pending=None)


def set_mode(name):
    state["mode"] = name
    cam["pending"] = preset(name)            # applied on the next frame; None leaves the camera where it is
    cam["last_y"] = p.car_y


# ---------------- first person in the machine room ----------------
import math
EYE_H = 1.65
WALL_T = getattr(GEO, "WALL", 0.2)
_wx0, _wx1, _wz0, _wz1 = GEO.HX0 - WALL_T, GEO.HX1 + WALL_T, GEO.HZ0 - WALL_T, GEO.HZ1 + WALL_T
MR_X0, MR_X1 = _wx0 - 0.4 + WALL_T, _wx1 + 0.6 - WALL_T          # inner faces of the machine-room walls
MR_Z0, MR_Z1 = _wz0 - 0.2 + WALL_T, _wz1 + 0.5 - WALL_T
_ccx, _ccz = _wx0 - 0.4 + 0.75, _wz0 - 0.2 + WALL_T + 0.2
OBST = [   # (x0, x1, z0, z1) footprints you cannot walk through
    (GEO.SHEAVE[0] - 0.5, GEO.GEARBOX[0] + 0.5, GEO.SHEAVE[2] - 0.45, GEO.MOTOR_Z + 0.35),   # machine on its bedplate
    (_ccx - 0.42, _ccx + 0.42, MR_Z0, _ccz + 0.25),                                         # controller cabinet
    (GEO.GOV[0] - 0.3, GEO.GOV[0] + 0.3, GEO.GOV[2] - 0.25, GEO.GOV[2] + 0.12),             # governor
]
BODY_R = 0.25
fp = dict(x=MR_X1 - 0.35, z=MR_Z1 - 0.32, yaw=-0.85, pitch=-0.28, t=time.time(), mouse=None)   # just inside the door


def _blocked(x, z):
    if not (MR_X0 + BODY_R < x < MR_X1 - BODY_R and MR_Z0 + BODY_R < z < MR_Z1 - BODY_R):
        return True
    return any(a - BODY_R < x < b + BODY_R and c - BODY_R < z < d + BODY_R for a, b, c, d in OBST)


def fp_camera():
    cy, sy = math.cos(fp["pitch"]), math.sin(fp["pitch"])
    eye = V(fp["x"], GEO.MR + EYE_H, fp["z"])
    look = V(fp["x"] + math.sin(fp["yaw"]) * cy, GEO.MR + EYE_H + sy, fp["z"] - math.cos(fp["yaw"]) * cy)
    return eye, look


try:
    import ctypes
    from ctypes import wintypes
    _u32 = ctypes.windll.user32
except Exception:
    _u32 = None
_prev_keys = {}


def _down(vk):
    return bool(_u32.GetAsyncKeyState(vk) & 0x8000)


def _pressed(vk):
    now = _down(vk)
    was = _prev_keys.get(vk, False)
    _prev_keys[vk] = now
    return now and not was


def _window_focused():
    if _u32 is None:
        return False
    h = _u32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(256)
    _u32.GetWindowTextW(h, buf, 256)
    return buf.value.startswith("ElevAI · ascensor")


def keys():
    """Hotkeys and first-person movement, read only while the 3D window has the focus."""
    now = time.time()
    dt = min(0.1, now - fp["t"]); fp["t"] = now
    if not _window_focused():
        fp["mouse"] = None
        return
    if _pressed(ord("F")):
        set_mode("libre" if state["mode"] == "fp" else "fp")
    if _pressed(ord("L")):
        set_mode("libre")
    if _pressed(ord("C")):
        set_mode("cabina")
    if state["mode"] != "fp":
        return
    run_k = 2.5 if _down(0x10) else 1.0
    sp = 1.4 * run_k * dt
    fwd = (_down(ord("W")) - _down(ord("S"))) * sp
    side = (_down(ord("D")) - _down(ord("A"))) * sp
    s, c = math.sin(fp["yaw"]), math.cos(fp["yaw"])
    dx, dz = fwd * s + side * c, -fwd * c + side * s
    if not _blocked(fp["x"] + dx, fp["z"]):
        fp["x"] += dx
    if not _blocked(fp["x"], fp["z"] + dz):
        fp["z"] += dz
    fp["yaw"] += (_down(0x27) - _down(0x25)) * 1.6 * dt          # right / left arrows
    fp["pitch"] += (_down(0x26) - _down(0x28)) * 1.1 * dt        # up / down arrows
    if _down(0x02):                                              # right mouse held: mouse look
        pt = wintypes.POINT(); _u32.GetCursorPos(ctypes.byref(pt))
        if fp["mouse"] is not None:
            fp["yaw"] += (pt.x - fp["mouse"][0]) * 0.004
            fp["pitch"] -= (pt.y - fp["mouse"][1]) * 0.004
        fp["mouse"] = (pt.x, pt.y)
    else:
        fp["mouse"] = None
    fp["pitch"] = max(-math.radians(80), min(math.radians(80), fp["pitch"]))


# ---------------- control panel (tkinter, same process) ----------------
panel = None
if not args.no_panel:
    try:
        import tkinter as tk
        from tkinter import ttk

        class Panel:
            def __init__(self):
                r = self.root = tk.Tk()
                r.title("ElevAI · controles")
                r.geometry("+1610+30")
                r.attributes("-topmost", True)
                r.protocol("WM_DELETE_WINDOW", lambda: None)      # closing the 3D window ends everything
                pad = dict(padx=6, pady=3)
                f = ttk.LabelFrame(r, text="Cámara"); f.pack(fill="x", **pad)
                self.mode = tk.StringVar(value=state["mode"])
                for i, (k, lbl) in enumerate([("libre", "Libre"), ("cabina", "Seguir cabina"), ("maquina", "Máquina"),
                                              ("foso", "Foso"), ("edificio", "Edificio"), ("puerta", "Puerta"),
                                              ("fp", "Primera persona (sala de máquinas)")]):
                    ttk.Radiobutton(f, text=lbl, value=k, variable=self.mode,
                                    command=lambda k=k: set_mode(k)).grid(row=i // 2, column=i % 2, columnspan=2 if k == "fp" else 1, sticky="w", padx=4)
                ttk.Label(f, text="Mouse: izq. orbita · der. desplaza · rueda zoom\n"
                              "Teclas en la ventana 3D: F primera persona · L libre · C cabina\n"
                              "Primera persona: W A S D caminar · Shift correr · flechas o botón der. mirar",
                          foreground="#555", justify="left").grid(row=4, column=0, columnspan=2, sticky="w", padx=4)

                f = ttk.LabelFrame(r, text="Escenario"); f.pack(fill="x", **pad)
                opts = ["sano"] + [f"{k} {s}" for k in FAULTS.FAULTS for s in (0.15, 0.3, 0.6)]
                cur = f"{args.fault} {args.severity:g}" if args.fault else "sano"
                self.scn = tk.StringVar(value=cur if cur in opts else opts[0])
                ttk.Combobox(f, textvariable=self.scn, values=opts, state="readonly", width=24).grid(row=0, column=0, padx=4, pady=2)
                ttk.Button(f, text="Reiniciar", command=self.restart).grid(row=0, column=1, padx=4)

                f = ttk.LabelFrame(r, text="Simulación"); f.pack(fill="x", **pad)
                self.pause_btn = ttk.Button(f, text="Pausa", command=self.toggle_pause)
                self.pause_btn.grid(row=0, column=0, padx=4, pady=2)
                self.speed = tk.StringVar(value=f"{state['speed']:g}x")
                for i, s in enumerate((0.25, 1, 3)):
                    ttk.Radiobutton(f, text=f"{s:g}x", value=f"{s:g}x", variable=self.speed,
                                    command=lambda s=s: self.set_speed(s)).grid(row=0, column=1 + i, padx=2)

                f = ttk.LabelFrame(r, text="En vivo"); f.pack(fill="x", **pad)
                self.vals = {}
                for i, (k, lbl) in enumerate([("floor", "Piso"), ("v", "Velocidad cabina"), ("ih", "Corriente motor"),
                                              ("door", "Apertura puerta"), ("id", "Corriente puerta"), ("brake", "Freno"),
                                              ("load", "Carga"), ("rtf", "Tiempo real")]):
                    ttk.Label(f, text=lbl).grid(row=i, column=0, sticky="w", padx=4)
                    self.vals[k] = ttk.Label(f, text="-", width=16, anchor="e", font=("Consolas", 10))
                    self.vals[k].grid(row=i, column=1, sticky="e", padx=4)
                self.n = 0

            def restart(self):
                s = self.scn.get()
                state["restart"] = [] if s == "sano" else s.split()

            def toggle_pause(self):
                state["paused"] = not state["paused"]
                self.pause_btn.config(text="Seguir" if state["paused"] else "Pausa")

            def set_speed(self, s):
                state["speed"] = s
                clock_reset()

            def update(self, rtf):
                self.n += 1
                if self.mode.get() != state["mode"]:
                    self.mode.set(state["mode"])
                if self.n % 6 == 0:
                    v = self.vals
                    fl = p.floor_at()
                    v["floor"].config(text=f"{fl}" if fl is not None else f"{p.car_y / FH:.2f} (entre pisos)")
                    v["v"].config(text=f"{p.car_v:+.2f} m/s")
                    v["ih"].config(text=f"{live['i_h']:.1f} A")
                    v["door"].config(text=f"{p.door_x * 1000:.0f} mm")
                    v["id"].config(text=f"{live['i_d']:.2f} A")
                    v["brake"].config(text="cerrado" if p.brake_on else "abierto")
                    v["load"].config(text=f"{run.load:.0f} kg")
                    v["rtf"].config(text=f"{rtf:.2f}x")
                self.root.update()

        panel = Panel()
    except Exception as e:
        print(f"sin panel de controles ({e})")

# ---------------- loop ----------------
FPS = 60
steps_per_frame = max(1, int(round(1 / (FPS * p.dt))))
count = [0]
clock = dict(wall0=time.time(), sim0=p.sys.GetChTime())
shot_done = [False]
orig = p.step


def clock_reset():
    clock["wall0"], clock["sim0"] = time.time(), p.sys.GetChTime()


def frame():
    if not vis.Run():
        raise SystemExit
    if cam["pending"] is not None and backend == "vsg":
        e, t = cam["pending"]
        vis.SetCameraPosition(e); vis.SetCameraTarget(t)
        cam["pending"] = None
    if state["mode"] == "cabina" and backend == "vsg":
        dy = p.car_y - cam["last_y"]
        if dy:
            e, t = vis.GetCameraPosition(), vis.GetCameraTarget()
            vis.SetCameraPosition(V(e.x, e.y + dy, e.z)); vis.SetCameraTarget(V(t.x, t.y + dy, t.z))
    cam["last_y"] = p.car_y
    if _u32 is not None and backend == "vsg":
        keys()
        if state["mode"] == "fp":
            e, t = fp_camera()
            vis.SetCameraPosition(e); vis.SetCameraTarget(t)
        fov = 75 if state["mode"] == "fp" else 50
        if cam.get("fov") != fov:
            vis.SetCameraAngleDeg(fov); cam["fov"] = fov
    ropes.update()
    vis.BeginScene(); vis.Render(); vis.EndScene()
    wall = time.time() - clock["wall0"]
    rtf = (p.sys.GetChTime() - clock["sim0"]) / wall if wall > 0.2 else state["speed"]
    if panel is not None:
        panel.update(rtf)
    if state["restart"] is not None:
        raise SystemExit("restart")


def step(*a):
    orig(*a)
    count[0] += 1
    if count[0] % steps_per_frame:
        return
    frame()
    while state["paused"]:
        frame(); time.sleep(1 / FPS)
        clock_reset()
    if args.shot and not shot_done[0] and p.sys.GetChTime() >= args.shot_after:
        os.makedirs(os.path.dirname(os.path.abspath(args.shot)), exist_ok=True)
        vis.WriteImageToFile(args.shot)
        if backend == "vsg":
            vis.Render()                          # VSG writes the image on the next frame
        shot_done[0] = True
        print(f"captura: {args.shot}")
        if args.quit_after_shot:
            raise SystemExit
    lag = (p.sys.GetChTime() - clock["sim0"]) / state["speed"] - (time.time() - clock["wall0"])
    if lag > 0:
        time.sleep(lag)


p.step = step
reason = None
try:
    while True:
        rec = run.trip()
        print(f"viaje {rec['origin']} -> {rec['dest']}  nivelación {rec['level_err'] * 1000:+.1f} mm", flush=True)
        clock_reset()
        t_idle = time.time()
        while time.time() - t_idle < 0.3:          # short stop between calls, window stays live
            frame(); time.sleep(1 / FPS)
        clock_reset()
except SystemExit as e:
    reason = e.code

if reason == "restart":
    # a new scenario needs a new Chrono system: start a fresh process with the same view options
    keep = ["--xray", str(args.xray), "--slice", args.slice or "none", "--cam", state["mode"], "--speed", str(state["speed"])]
    if args.no_shadows:
        keep.append("--no-shadows")
    if args.irr:
        keep.append("--irr")
    subprocess.Popen([sys.executable, os.path.abspath(__file__), *state["restart"], *keep], cwd=os.path.dirname(os.path.abspath(__file__)))
