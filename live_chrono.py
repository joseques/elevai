"""Watch the elevator live in Chrono's own 3D window (VSG), with the same model the experiments use.

The car makes trips between random floors with the drive, the SIDOOR controller and the kit
running; every frame is what Chrono is computing right now.

Windows (Miniforge/Miniconda prompt):
    conda create -n chrono -c conda-forge -c projectchrono pychrono=10 numpy
    conda activate chrono
    cd elevai
    python live_chrono.py                 # healthy
    python live_chrono.py brake_drag 0.6  # with a fault and its severity

Mouse: left drag orbits, right drag pans, wheel zooms. Close the window to stop.
"""
import sys, time
import pychrono as chrono
import pychrono.vsg3d as chronovsg
from elevsim.sim_full import Run
from elevsim import geometry as GEO

fault = sys.argv[1] if len(sys.argv) > 1 else None
sev = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
run = Run(fault=fault, severity=sev, seed=5)
p = run.plant
V = chrono.ChVector3d

# ropes for the picture only: zero-stiffness spring elements drawn as segments (they add no force)
def rope(b1, p1, b2, p2, color=(0.15, 0.15, 0.17)):
    l = chrono.ChLinkTSDA(); l.Initialize(b1, b2, False, V(*p1), V(*p2))
    l.SetSpringCoefficient(0); l.SetDampingCoefficient(0)
    seg = chrono.ChVisualShapeSegment(); seg.SetColor(chrono.ChColor(*color)); l.AddVisualShape(seg)
    p.sys.Add(l)

S, D = GEO.SHEAVE, GEO.DEFL
car0, cw0 = p.car.GetPos(), p.cw.GetPos()
for dx in (-0.045, -0.015, 0.015, 0.045):       # 4 hoist ropes: car -> sheave front, sheave back -> deflector, deflector back -> cw
    x = S[0] + dx
    rope(p.car, (x, car0.y + GEO.CAR_HITCH[1] + 0.25, GEO.CAR_HITCH[2]), p.ground, (x, S[1], S[2] + GEO.SHEAVE_R))
    rope(p.ground, (x, S[1], S[2] - GEO.SHEAVE_R), p.ground, (x, D[1] + GEO.DEFL_R * 0.7, D[2] + GEO.DEFL_R * 0.7))
    rope(p.cw, (x, cw0.y + GEO.CW_HITCH[1], D[2] - GEO.DEFL_R), p.ground, (x, D[1], D[2] - GEO.DEFL_R))
gcol = (0.54, 0.43, 0.12)
rope(p.car, (GEO.GOV_ARM[0], car0.y + GEO.GOV_ARM[1], GEO.GOV_ARM[2]), p.ground, (GEO.GOV[0] - GEO.GOV_R, GEO.GOV[1], GEO.GOV[2]), gcol)
rope(p.car, (GEO.GOV_ARM[0], car0.y + GEO.GOV_ARM[1], GEO.GOV_ARM[2]), p.ground, (GEO.GOV_PIT[0] - GEO.GOV_R, GEO.GOV_PIT[1], GEO.GOV_PIT[2]), gcol)
rope(p.ground, (GEO.GOV[0] + GEO.GOV_R, GEO.GOV[1], GEO.GOV[2]), p.ground, (GEO.GOV_PIT[0] + GEO.GOV_R, GEO.GOV_PIT[1], GEO.GOV_PIT[2]), gcol)

vis = chronovsg.ChVisualSystemVSG()
vis.AttachSystem(p.sys)
vis.SetWindowTitle("ElevAI · ascensor en Chrono" + (f" · {fault} {sev}" if fault else ""))
vis.SetWindowSize(1400, 900)
vis.SetCameraVertical(chrono.CameraVerticalDir_Y)
vis.AddCamera(V(6, 3, 7), V(0.5, 1.5, 0))
vis.SetLightDirection(1.2, 0.9)
vis.SetBackgroundColor(chrono.ChColor(0.83, 0.85, 0.87))
vis.Initialize()

FPS = 60
steps_per_frame = int(round(1 / (FPS * p.dt)))
count = [0]
wall0, sim0 = time.time(), p.sys.GetChTime()
orig = p.step


def step(*a):
    orig(*a)
    count[0] += 1
    if count[0] % steps_per_frame == 0:
        if not vis.Run():
            raise SystemExit
        vis.SetCameraTarget(V(0.5, p.car_y + 1.4, 0))
        vis.BeginScene(); vis.Render(); vis.EndScene()
        lag = (p.sys.GetChTime() - sim0) - (time.time() - wall0)    # keep it in real time
        if lag > 0:
            time.sleep(lag)


p.step = step
while True:
    rec = run.trip()
    print(f"viaje {rec['origin']} -> {rec['dest']}  nivelación {rec['level_err'] * 1000:+.1f} mm")
    wall0, sim0 = time.time(), p.sys.GetChTime()
    time.sleep(0.3)
