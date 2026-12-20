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

Views (keys 1-8 with the 3D window or the panel in front, or the panel's buttons):
  1 Libre: fly anywhere. W A S D move along the view, E/Space up, Q/Ctrl down, Shift fast, mouse drag or arrows look
  2 Orbitar: Chrono's mouse camera (left drag orbits, right drag pans, wheel zooms)
  3 follow the car, 4 machine room, 5 pit, 6 whole building, 7 landing door
  8 walk in the machine room (W A S D, Shift, mouse drag or arrows; walls and machines are solid)
Other keys: F walk/orbit, L fly, C follow the car, P pause, O open/close the box nearest the camera,
H Chrono's debug counters. Close the 3D window to stop.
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

CAM_ALIASES = {"car": "cabina", "machine": "maquina", "pit": "foso", "building": "edificio", "free": "libre", "orbit": "orbita"}
ap = argparse.ArgumentParser()
ap.add_argument("fault", nargs="?")
ap.add_argument("severity", nargs="?", type=float, default=0.6)
ap.add_argument("--xray", type=float, default=1.0, help="building opacity, 1 = solid")
ap.add_argument("--slice", default="x:1.78", help="cut the building at axis:value and drop the side beyond it (x:1.78; -x:-1.0 drops the side below; none)")
ap.add_argument("--cam", default="cabina", help="libre (fly), orbita, cabina, maquina, foso, edificio, puerta, fp (walk in the machine room)")
ap.add_argument("--shot", help="save a screenshot to this path")
ap.add_argument("--shot-after", type=float, default=6.0, help="simulated seconds before the screenshot")
ap.add_argument("--quit-after-shot", action="store_true")
ap.add_argument("--speed", type=float, default=1.0)
ap.add_argument("--eye", help="start camera position x,y,z (with --look)")
ap.add_argument("--look", help="start camera target x,y,z")
ap.add_argument("--no-panel", action="store_true")
ap.add_argument("--script", help="timed camera changes for demos/tests, e.g. 2:maquina,4:libre (simulated seconds)")
ap.add_argument("--fp-at", help="first-person start x,z,yaw,pitch (radians) in the machine room")
ap.add_argument("--open-lids", action="store_true", help="start with every box lid and the cabinet door open")
ap.add_argument("--debug-colors", action="store_true", help="hoist red, governor green, travelling cable magenta")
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
if args.open_lids:
    p.set_all_lids(True)
V = chrono.ChVector3d
ropes = Ropes(p, (0.9, 0.1, 0.1), (0.1, 0.9, 0.1), (0.9, 0.1, 0.9)) if args.debug_colors else Ropes(p)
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
    if _slice is not None and _slice[0] == "z":        # building opened at the front: look from the front
        return {
            "cabina": (V(2.4, y + 2.6, 7.5), V(0.4, y + 1.4, 0.1)),
            "maquina": (V(2.2, GEO.MR + 2.1, 1.3), V(0.4, GEO.MR + 0.6, -0.3)),
            "foso": (V(1.8, GEO.PIT + 1.9, 4.6), V(0.4, GEO.PIT + 0.4, -0.2)),
            "edificio": (V(9, GEO.TOP / 2 + 2, 26), V(0.4, GEO.TOP / 2, -0.1)),
            "puerta": (V(3.2, fy + 1.7, 3.4), V(0.4, fy + 1.1, 0.8)),
        }.get(name)
    return {
        "cabina": (V(7.5, y + 2.6, 2.6), V(0.4, y + 1.4, 0.1)),
        "maquina": (V(2.2, GEO.MR + 2.1, 1.3), V(0.4, GEO.MR + 0.6, -0.3)),
        "foso": (V(4.6, GEO.PIT + 1.9, 1.6), V(0.4, GEO.PIT + 0.4, -0.2)),
        "edificio": (V(26, GEO.TOP / 2 + 2, 8), V(0.4, GEO.TOP / 2, -0.1)),
        "puerta": (V(3.2, fy + 1.7, 3.4), V(0.4, fy + 1.1, 0.8)),
    }.get(name)


title = "ElevAI - ascensor en Chrono" + (f" - {args.fault} {args.severity}" if args.fault else " - sano")
eye, target = preset(args.cam) or preset("cabina")
if args.eye and args.look:
    eye, target = (V(*map(float, s.split(","))) for s in (args.eye, args.look))
    if args.cam not in ("libre", "orbita"):
        args.cam = "orbita"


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
    vis.SetBaseGuiVisibility(False)              # Chrono's debug counters; H shows them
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
cam = dict(last_y=p.car_y)
import math

# ---------------- camera modes ----------------
# The camera is ours in every mode: VSG's trackball never sees the mouse or keyboard (see _hook_vsg_window),
# up is always +Y, nothing ever rolls.
# libre    fly anywhere: W A S D move along the view, E / Space up, Q / Ctrl down, Shift fast, wheel forward,
#          mouse drag (either button) or arrows to look
# orbita   turntable around a point (default the centre of the building): left drag turns around the vertical
#          and tilts (clamped), right or middle drag moves the point, wheel zooms
# cabina   the same orbit, its point rides up and down with the car
# maquina, foso, edificio, puerta: orbit around that place
# fp       walk in the machine room at eye height; the mouse only turns the head, walls and machines are solid
MODES = [("libre", "Libre (volar)"), ("orbita", "Orbitar edificio"), ("cabina", "Seguir cabina"), ("maquina", "Sala de máquinas"),
         ("foso", "Foso"), ("edificio", "Edificio entero"), ("puerta", "Puerta de piso"), ("fp", "Caminar en sala de máq.")]
_ORBIT_HELP = "Mouse: izq. girar · der. o rueda apretada: mover · rueda: zoom"
MODE_HELP = {
    "libre": "W A S D moverse · E / Espacio subir · Q / Ctrl bajar\nShift rápido · arrastrar el mouse o flechas: mirar",
    "cabina": "Gira alrededor de la cabina y la sigue\n" + _ORBIT_HELP,
    "fp": "W A S D caminar · Shift correr\narrastrar el mouse o flechas: mirar",
}
for _k in ("orbita", "maquina", "foso", "edificio", "puerta"):
    MODE_HELP[_k] = "Gira alrededor de un punto, sin inclinarse nunca\n" + _ORBIT_HELP
CENTER = (GEO.CAR_X, (GEO.PIT + GEO.MR) / 2, 0.0)
PITCH_MAX = math.radians(85)
look = dict(x=0.0, y=0.0, z=0.0, yaw=0.0, pitch=0.0, t=time.time())       # fly camera
orb = dict(tx=CENTER[0], ty=CENTER[1], tz=CENTER[2], yaw=0.0, pitch=0.0, dist=20.0)   # orbit camera


def _dir(yaw, pitch):
    cp = math.cos(pitch)
    return math.sin(yaw) * cp, math.sin(pitch), -math.cos(yaw) * cp


def _aim_from(e, t):
    d = V(t.x - e.x, t.y - e.y, t.z - e.z)
    n = math.sqrt(d.x * d.x + d.y * d.y + d.z * d.z) or 1.0
    return math.atan2(d.x / n, -d.z / n), math.asin(max(-1.0, min(1.0, d.y / n)))


def _orbit_from(e, t):
    yaw, pitch = _aim_from(e, t)
    orb.update(tx=t.x, ty=t.y, tz=t.z, yaw=yaw, pitch=max(-PITCH_MAX, min(PITCH_MAX, pitch)),
               dist=max(0.3, math.sqrt((t.x - e.x) ** 2 + (t.y - e.y) ** 2 + (t.z - e.z) ** 2)))


def set_mode(name):
    if name not in dict(MODES):
        return
    e, t = driven_camera()
    if name == "libre" and state["mode"] != "libre":
        look.update(x=e.x, y=e.y, z=e.z)
        look["yaw"], look["pitch"] = _aim_from(e, t)
    elif name == "orbita":
        _orbit_from(e, V(*CENTER))
    elif preset(name) is not None:
        _orbit_from(*preset(name))
    state["mode"] = name
    cam["last_y"] = p.car_y


# ---------------- first person in the machine room ----------------
EYE_H = 1.65
WALL_T = getattr(GEO, "WALL", 0.2)
_wx0, _wx1, _wz0, _wz1 = GEO.HX0 - WALL_T, GEO.HX1 + WALL_T, GEO.HZ0 - WALL_T, GEO.HZ1 + WALL_T
if hasattr(GEO, "MR_IN"):                                        # inner faces of the machine-room walls
    MR_X0, MR_X1, MR_Z0, MR_Z1 = GEO.MR_IN
    CABINET = (-1.4, -1.1 + 0.1, -1.35, -0.55 + 0.1)             # with a little room for its door handle
else:
    MR_X0, MR_X1 = _wx0 - 0.4 + WALL_T, _wx1 + 0.6 - WALL_T
    MR_Z0, MR_Z1 = _wz0 - 0.2 + WALL_T, _wz1 + 0.5 - WALL_T
    _ccx, _ccz = _wx0 - 0.4 + 0.75, _wz0 - 0.2 + WALL_T + 0.2
    CABINET = (_ccx - 0.42, _ccx + 0.42, MR_Z0, _ccz + 0.25)
OBST = [   # (x0, x1, z0, z1) footprints you cannot walk through
    (GEO.SHEAVE[0] - 0.5, GEO.GEARBOX[0] + 0.5, GEO.SHEAVE[2] - 0.45, GEO.MOTOR_Z + 0.35),   # machine on its bedplate
    CABINET,                                                                                # controller cabinet
    (GEO.GOV[0] - 0.3, GEO.GOV[0] + 0.3, GEO.GOV[2] - 0.25, GEO.GOV[2] + 0.12),             # governor
]
BODY_R = 0.25
fp = dict(x=MR_X1 - 0.35, z=MR_Z1 - 0.32, yaw=-0.85, pitch=-0.28)   # just inside the door
if args.fp_at:
    fp.update(zip(("x", "z", "yaw", "pitch"), map(float, args.fp_at.split(","))))


def _blocked(x, z):
    if not (MR_X0 + BODY_R < x < MR_X1 - BODY_R and MR_Z0 + BODY_R < z < MR_Z1 - BODY_R):
        return True
    return any(a - BODY_R < x < b + BODY_R and c - BODY_R < z < d + BODY_R for a, b, c, d in OBST)


# ---------------- mouse and keyboard ----------------
try:
    import ctypes
    from ctypes import wintypes
    _u32 = ctypes.windll.user32
except Exception:
    _u32 = None
_prev_keys = {}
mouse = dict(dx=0, dy=0, wheel=0.0, buttons=set(), last=None, hwnd=None)


def _hook_vsg_window():
    """Take the 3D window's mouse and keyboard messages away from VSG (its trackball rolls the camera and
    binds W A S D) and keep the mouse moves and wheel for our own camera. The window still gets everything
    else (paint, resize, close)."""
    if _u32 is None or backend != "vsg":
        return
    hw = [None]
    proto = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def each(h, _):
        pid = wintypes.DWORD(); _u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        cls = ctypes.create_unicode_buffer(64); _u32.GetClassNameW(h, cls, 64)
        if pid.value == os.getpid() and cls.value.startswith("vsg"):
            hw[0] = h
        return True
    _u32.EnumWindows(proto(each), 0)
    if hw[0] is None:
        print("no encontré la ventana VSG; el mouse queda en manos de VSG")
        return
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM)
    _u32.SetWindowLongPtrW.restype = ctypes.c_void_p
    _u32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    _u32.CallWindowProcW.restype = LRESULT
    _u32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
    u, ms, cs = _u32, mouse, ctypes.c_short                   # the callback keeps its own references (it outlives module globals)
    DOWN = {0x201: "l", 0x204: "r", 0x207: "m"}
    UP = {0x202: "l", 0x205: "r", 0x208: "m"}

    def proc(h, msg, wp, lp):
        if 0x200 <= msg <= 0x20E:                                   # mouse
            x, y = cs(lp & 0xFFFF).value, cs((lp >> 16) & 0xFFFF).value
            if msg in DOWN:
                ms["buttons"].add(DOWN[msg]); ms["last"] = (x, y); u.SetCapture(h); u.SetFocus(h)
            elif msg in UP:
                ms["buttons"].discard(UP[msg])
                if not ms["buttons"]:
                    u.ReleaseCapture()
            elif msg == 0x200 and ms["buttons"]:
                if ms["last"] is not None:
                    ms["dx"] += x - ms["last"][0]; ms["dy"] += y - ms["last"][1]
                ms["last"] = (x, y)
            elif msg == 0x20A:
                ms["wheel"] += cs((wp >> 16) & 0xFFFF).value / 120.0
            return 0
        if msg in (0x100, 0x101, 0x102):                            # keys: read with GetAsyncKeyState instead
            return 0
        if msg == 0x0215:                                           # lost the mouse capture
            ms["buttons"].clear()
        return u.CallWindowProcW(old, h, msg, wp, lp)
    mouse["proc"] = WNDPROC(proc)                                   # keep a reference: Windows calls it
    old = _u32.SetWindowLongPtrW(hw[0], -4, ctypes.cast(mouse["proc"], ctypes.c_void_p))
    mouse["hwnd"] = hw[0]
    import atexit
    atexit.register(lambda: u.SetWindowLongPtrW(hw[0], -4, old))     # give the window back to VSG on exit


def _down(vk):
    return bool(_u32.GetAsyncKeyState(vk) & 0x8000)


def _pressed(vk):
    now = _down(vk)
    was = _prev_keys.get(vk, False)
    _prev_keys[vk] = now
    return now and not was


def _ours_focused():
    """Keys count while the 3D window or the control panel (both this process) is in front."""
    if _u32 is None:
        return False
    pid = wintypes.DWORD()
    _u32.GetWindowThreadProcessId(_u32.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value == os.getpid()


def keys():
    """Hotkeys and camera input: mouse from the 3D window, keys while one of our windows has the focus."""
    now = time.time()
    dt = min(0.1, now - look["t"]); look["t"] = now
    mdx, mdy, wheel, btn = mouse["dx"], mouse["dy"], mouse["wheel"], set(mouse["buttons"])
    mouse.update(dx=0, dy=0, wheel=0.0)
    focused = _ours_focused()
    if focused:
        for i, (k, _) in enumerate(MODES):
            if _pressed(ord("1") + i):
                set_mode(k)
        if _pressed(ord("F")):
            set_mode("orbita" if state["mode"] == "fp" else "fp")
        if _pressed(ord("L")):
            set_mode("libre")
        if _pressed(ord("C")):
            set_mode("cabina")
        if _pressed(ord("P")):
            state["paused"] = not state["paused"]
        if _pressed(ord("H")) and backend == "vsg":
            vis.ToggleBaseGuiVisibility()
        if _pressed(ord("O")):
            toggle_nearest_lid()
    k = (lambda vk: _down(vk)) if focused else (lambda vk: False)
    m = state["mode"]
    turn_x = (k(0x27) - k(0x25)) * 1.6 * dt                          # arrows
    turn_y = (k(0x26) - k(0x28)) * 1.1 * dt
    if m in ("libre", "fp"):
        o = look if m == "libre" else fp
        if btn:                                                       # any button: turn the head
            turn_x += mdx * 0.004; turn_y -= mdy * 0.004
        o["yaw"] += turn_x
        o["pitch"] = max(-PITCH_MAX, min(PITCH_MAX, o["pitch"] + turn_y))
        sp = (3.0 if m == "libre" else 1.4) * ((4.0 if m == "libre" else 2.5) if k(0x10) else 1.0) * dt
        fwd = (k(ord("W")) - k(ord("S"))) * sp
        side = (k(ord("D")) - k(ord("A"))) * sp
        s, c = math.sin(o["yaw"]), math.cos(o["yaw"])
        if m == "libre":
            fwd += wheel * 0.6
            dx, dy, dz = _dir(o["yaw"], o["pitch"])
            up = ((k(ord("E")) or k(0x20)) - (k(ord("Q")) or k(0x11))) * sp
            o["x"] += fwd * dx + side * c
            o["y"] += fwd * dy + up
            o["z"] += fwd * dz + side * s
        else:
            dx, dz = fwd * s + side * c, -fwd * c + side * s
            if not _blocked(o["x"] + dx, o["z"]):
                o["x"] += dx
            if not _blocked(o["x"], o["z"] + dz):
                o["z"] += dz
        return
    # orbit modes: turntable around (tx, ty, tz)
    if "l" in btn:
        turn_x += mdx * 0.006; turn_y += mdy * 0.006
    orb["yaw"] += turn_x
    orb["pitch"] = max(-PITCH_MAX, min(PITCH_MAX, orb["pitch"] - turn_y))
    if btn & {"r", "m"}:
        s = orb["dist"] * 0.0013
        c, sn = math.cos(orb["yaw"]), math.sin(orb["yaw"])
        fx, fy, fz = _dir(orb["yaw"], orb["pitch"])
        rx, rz = c, sn                                               # right, horizontal
        ux, uy, uz = -fy * rz, rz * fx - rx * fz, fy * rx            # up = right x forward
        orb["tx"] += -mdx * s * rx + mdy * s * ux
        orb["ty"] += mdy * s * uy
        orb["tz"] += -mdx * s * rz + mdy * s * uz
    if wheel:
        orb["dist"] = max(0.3, min(90.0, orb["dist"] * 0.88 ** wheel))


def toggle_nearest_lid():
    """O: open or close the box lid / cabinet door closest to the camera."""
    if not p.lids:
        return
    e = driven_camera()[0]
    def dist(k):
        b = p.lids[k]["body"].GetPos()
        return (b.x - e.x) ** 2 + (b.y - e.y) ** 2 + (b.z - e.z) ** 2
    p.toggle_lid(min(p.lids, key=dist))


def driven_camera():
    """(eye, target) of the current mode."""
    m = state["mode"]
    if m == "libre":
        dx, dy, dz = _dir(look["yaw"], look["pitch"])
        return V(look["x"], look["y"], look["z"]), V(look["x"] + dx, look["y"] + dy, look["z"] + dz)
    if m == "fp":
        y = GEO.MR + EYE_H
        dx, dy, dz = _dir(fp["yaw"], fp["pitch"])
        return V(fp["x"], y, fp["z"]), V(fp["x"] + dx, y + dy, fp["z"] + dz)
    dx, dy, dz = _dir(orb["yaw"], orb["pitch"])
    d = orb["dist"]
    return V(orb["tx"] - dx * d, orb["ty"] - dy * d, orb["tz"] - dz * d), V(orb["tx"], orb["ty"], orb["tz"])


# start camera: from --eye/--look or the preset
if state["mode"] == "libre":
    look.update(x=eye.x, y=eye.y, z=eye.z)
    look["yaw"], look["pitch"] = _aim_from(eye, target)
else:
    _orbit_from(eye, target)
_hook_vsg_window()


def restart_with(extra_view=None, scenario=None):
    """Ask the loop to start a fresh process (new scenario or new cut / x-ray), keeping the camera."""
    view = dict(xray=args.xray, slice=args.slice or "none")
    view.update(extra_view or {})
    sc = scenario if scenario is not None else ([args.fault, f"{args.severity:g}"] if args.fault else [])
    state["restart"] = (sc, view)


# ---------------- control panel (tkinter, same process) ----------------
panel = None
if not args.no_panel:
    try:
        import tkinter as tk
        from tkinter import ttk
        BG, FG, ACC, MUTED, BTN = "#1f2329", "#e8eaed", "#2f81f7", "#9aa4af", "#2c323a"
        SLICES = [("Corte lateral", "x:1.78"), ("Corte del frente", "z:0.95"), ("Sin corte (cerrado)", "none")]

        class Panel:
            def __init__(self):
                r = self.root = tk.Tk()
                r.title("ElevAI - controles")
                r.configure(bg=BG)
                r.geometry(f"+{1600 + 18}+30")
                r.attributes("-topmost", True)
                r.protocol("WM_DELETE_WINDOW", lambda: None)      # closing the 3D window ends everything
                st = ttk.Style(r); st.theme_use("clam")
                st.configure(".", background=BG, foreground=FG, fieldbackground=BTN, font=("Segoe UI", 10))
                st.configure("TLabel", background=BG, foreground=FG)
                st.configure("Muted.TLabel", foreground=MUTED, font=("Segoe UI", 9))
                st.configure("H.TLabel", font=("Segoe UI Semibold", 11))
                st.configure("Val.TLabel", font=("Consolas", 11))
                st.configure("TRadiobutton", background=BG, foreground=FG)
                st.configure("Horizontal.TScale", background=BG)
                st.map("TCombobox", fieldbackground=[("readonly", BTN)], foreground=[("readonly", FG)])

                def head(txt):
                    ttk.Label(r, text=txt, style="H.TLabel").pack(anchor="w", padx=12, pady=(12, 4))

                head("Vista")
                g = tk.Frame(r, bg=BG); g.pack(fill="x", padx=10)
                self.btns = {}
                for i, (k, lbl) in enumerate(MODES):
                    b = tk.Button(g, text=f"{i + 1}  {lbl}", anchor="w", relief="flat", bd=0, padx=8, pady=7,
                                  bg=BTN, fg=FG, activebackground=ACC, activeforeground="white",
                                  font=("Segoe UI", 10), command=lambda k=k: set_mode(k))
                    b.grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
                    self.btns[k] = b
                g.columnconfigure(0, weight=1); g.columnconfigure(1, weight=1)
                self.help = ttk.Label(r, text="", style="Muted.TLabel", justify="left")
                self.help.pack(anchor="w", padx=12, pady=(4, 0))
                ttk.Label(r, text="Teclas 1-8: cambiar vista · P pausa · H datos de Chrono",
                          style="Muted.TLabel").pack(anchor="w", padx=12)

                head("Edificio")
                f = tk.Frame(r, bg=BG); f.pack(fill="x", padx=12)
                ttk.Label(f, text="Rayos X").grid(row=0, column=0, sticky="w")
                self.xray = tk.DoubleVar(value=round(1.0 - args.xray, 2))
                self.xlbl = ttk.Label(f, text="", width=5)
                ttk.Scale(f, from_=0.0, to=0.9, variable=self.xray, length=170,
                          command=lambda _=None: self.xlbl.config(text=f"{self.xray.get() * 100:.0f}%")).grid(row=0, column=1, padx=6)
                self.xlbl.grid(row=0, column=2); self.xlbl.config(text=f"{self.xray.get() * 100:.0f}%")
                ttk.Label(f, text="Corte").grid(row=1, column=0, sticky="w", pady=4)
                cur = next((n for n, v in SLICES if v == (args.slice or "none")), None)
                vals = [n for n, _ in SLICES] + ([] if cur else [f"Otro ({args.slice})"])
                self.slice = tk.StringVar(value=cur or vals[-1])
                ttk.Combobox(f, textvariable=self.slice, values=vals, state="readonly", width=20).grid(row=1, column=1, columnspan=2, sticky="w", padx=6)
                self._button(r, "Aplicar edificio (reinicia la vista)", self.apply_view)

                if p.lids:
                    head("Cajas y tablero")
                    f = tk.Frame(r, bg=BG); f.pack(fill="x", padx=12)
                    self.lidvars = {}
                    for i, (k, L) in enumerate(p.lids.items()):
                        v = tk.BooleanVar(value=L["target"] != 0.0)
                        tk.Checkbutton(f, text=L["label"], variable=v, bg=BG, fg=FG, selectcolor=BTN, activebackground=BG,
                                       activeforeground=FG, anchor="w", font=("Segoe UI", 10),
                                       command=lambda k=k, v=v: p.set_lid(k, v.get())).grid(row=i, column=0, sticky="w")
                        self.lidvars[k] = v
                    self.all_btn = tk.Button(r, text="Abrir todas", relief="flat", bg=BTN, fg=FG, padx=10, pady=5,
                                             activebackground=ACC, activeforeground="white", command=self.toggle_all)
                    self.all_btn.pack(anchor="w", padx=12, pady=6)
                    ttk.Label(r, text="O abre o cierra la caja más cercana a la cámara", style="Muted.TLabel").pack(anchor="w", padx=12)

                head("Escenario")
                opts = ["sano"] + [f"{k} {s}" for k in FAULTS.FAULTS for s in (0.15, 0.3, 0.6)]
                cur = f"{args.fault} {args.severity:g}" if args.fault else "sano"
                self.scn = tk.StringVar(value=cur if cur in opts else opts[0])
                ttk.Combobox(r, textvariable=self.scn, values=opts, state="readonly", width=30).pack(anchor="w", padx=12)
                self._button(r, "Reiniciar con este escenario", self.restart)

                head("Simulación")
                f = tk.Frame(r, bg=BG); f.pack(fill="x", padx=12)
                self.pause_btn = tk.Button(f, text="Pausa (P)", relief="flat", bg=BTN, fg=FG, padx=10, pady=4,
                                           activebackground=ACC, command=self.toggle_pause)
                self.pause_btn.grid(row=0, column=0, padx=(0, 8))
                self.speed = tk.StringVar(value=f"{state['speed']:g}x")
                for i, s in enumerate((0.25, 1, 3)):
                    ttk.Radiobutton(f, text=f"{s:g}x", value=f"{s:g}x", variable=self.speed,
                                    command=lambda s=s: self.set_speed(s)).grid(row=0, column=1 + i, padx=3)

                head("En vivo")
                f = tk.Frame(r, bg=BG); f.pack(fill="x", padx=12)
                self.vals = {}
                for i, (k, lbl) in enumerate([("floor", "Piso"), ("v", "Velocidad cabina"), ("ih", "Corriente motor"),
                                              ("door", "Apertura puerta"), ("id", "Corriente puerta"), ("brake", "Freno"),
                                              ("load", "Carga"), ("rtf", "Tiempo real")]):
                    ttk.Label(f, text=lbl).grid(row=i, column=0, sticky="w", pady=1)
                    self.vals[k] = ttk.Label(f, text="-", width=17, anchor="e", style="Val.TLabel")
                    self.vals[k].grid(row=i, column=1, sticky="e")
                self.n = 0
                self.shown = None

            def _button(self, parent, text, cmd):
                tk.Button(parent, text=text, relief="flat", bg=BTN, fg=FG, padx=10, pady=5, activebackground=ACC,
                          activeforeground="white", command=cmd).pack(anchor="w", padx=12, pady=6)

            def apply_view(self):
                sl = dict(SLICES).get(self.slice.get(), args.slice or "none")
                restart_with(dict(xray=round(1.0 - self.xray.get(), 2), slice=sl))

            def restart(self):
                s = self.scn.get()
                restart_with(scenario=[] if s == "sano" else s.split())

            def toggle_all(self):
                p.set_all_lids(not any(L["target"] != 0.0 for L in p.lids.values()))

            def toggle_pause(self):
                state["paused"] = not state["paused"]

            def set_speed(self, s):
                state["speed"] = s
                clock_reset()

            def update(self, rtf):
                self.n += 1
                m = state["mode"]
                if self.shown != m:
                    for k, b in self.btns.items():
                        b.config(bg=ACC if k == m else BTN, fg="white" if k == m else FG)
                    self.help.config(text=MODE_HELP.get(m, ""))
                    self.shown = m
                self.pause_btn.config(text="Seguir (P)" if state["paused"] else "Pausa (P)")
                if p.lids:
                    any_open = False
                    for k, v in self.lidvars.items():
                        o = p.lids[k]["target"] != 0.0
                        any_open |= o
                        if v.get() != o:
                            v.set(o)
                    self.all_btn.config(text="Cerrar todas" if any_open else "Abrir todas")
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
fstat = dict(n=0, t0=time.time())     # rendered frames, for the rate printed with --shot
orig = p.step


def clock_reset():
    clock["wall0"], clock["sim0"] = time.time(), p.sys.GetChTime()


script = [(float(a), b) for a, b in (s.split(":") for s in args.script.split(","))] if args.script else []


def frame():
    if not vis.Run():
        raise SystemExit
    while script and p.sys.GetChTime() >= script[0][0]:
        set_mode(script.pop(0)[1])
    if state["mode"] == "cabina":
        orb["ty"] += p.car_y - cam["last_y"]
    cam["last_y"] = p.car_y
    if _u32 is not None and backend == "vsg":
        keys()
        e, tg = driven_camera()
        vis.SetCameraPosition(e); vis.SetCameraTarget(tg)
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
    fstat["n"] += 1
    while state["paused"]:
        frame(); time.sleep(1 / FPS)
        clock_reset()
    if args.shot and not shot_done[0] and p.sys.GetChTime() >= args.shot_after:
        os.makedirs(os.path.dirname(os.path.abspath(args.shot)), exist_ok=True)
        vis.WriteImageToFile(args.shot)
        if backend == "vsg":
            vis.Render()                          # VSG writes the image on the next frame
        shot_done[0] = True
        dt = time.time() - fstat["t0"]
        print(f"captura: {args.shot} ({fstat['n'] / dt:.0f} cuadros/s en {dt:.1f} s)" if dt > 0 else f"captura: {args.shot}")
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
    # a new scenario, cut or x-ray needs a new Chrono system: start a fresh process with the same camera
    sc, view = state["restart"]
    keep = ["--xray", str(view["xray"]), "--slice", view["slice"], "--speed", str(state["speed"])]
    if state["mode"] in ("libre", "orbita") and backend == "vsg":
        e, tg = driven_camera()
        keep += [f"--eye={e.x:.3f},{e.y:.3f},{e.z:.3f}", f"--look={tg.x:.3f},{tg.y:.3f},{tg.z:.3f}", "--cam", state["mode"]]
    else:
        keep += ["--cam", state["mode"]]
    if args.no_shadows:
        keep.append("--no-shadows")
    if args.irr:
        keep.append("--irr")
    subprocess.Popen([sys.executable, os.path.abspath(__file__), *sc, *keep], cwd=os.path.dirname(os.path.abspath(__file__)))
