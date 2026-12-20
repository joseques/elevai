"""Kit topology: one base unit in the machine room plus modules spread over the elevator.

The base unit is wired to the controller tap and to the hoist-motor current clamp; every
other module reaches it by radio. Each module owns some of the kit channels (KIT_COLS in
sim_full.py). Everything is read-only: no module can drive an input of the elevator.
"""
from dataclasses import dataclass, field


@dataclass
class Module:
    name: str
    place: str
    link: str                      # "base", "wired" or "radio"
    channels: list = field(default_factory=list)
    simulated: bool = True
    power: str = "mains"


MODULES = [
    Module("base", "machine room", "base", ["t", "acc_mr"], power="mains (controller 24 V aux)"),
    Module("controller_tap", "controller terminals", "wired",
           ["dir_up", "dir_down", "brake_release", "door_zone", "floor", "load_kg",
            "cmd_open", "cmd_close", "door_opened", "door_closed", "obstacle", "light_curtain"]),
    Module("hoist_clamp", "hoist motor phase", "wired", ["i_hoist"]),
    Module("brake_clamp", "brake coil wire", "wired", ["i_brake"]),
    Module("car_top", "car roof", "radio", ["acc_car", "i_door", "acc_door"], power="car lighting circuit"),
    Module("counterweight", "counterweight frame", "radio", ["acc_cw"], simulated=False, power="battery"),
    Module("pit", "pit floor, by the buffers", "radio", ["acc_pit", "buffer_hit"], simulated=False, power="pit socket"),
]


def channel_owner(col):
    for m in MODULES:
        if col in m.channels:
            return m.name
    return None


def split_by_module(row, cols):
    """Split one kit sample (row aligned with cols) into per-module packets, as the radio would carry them."""
    out = {}
    for c, v in zip(cols, row):
        out.setdefault(channel_owner(c) or "base", {})[c] = v
    return out


if __name__ == "__main__":
    from elevsim.sim_full import KIT_COLS
    missing = [c for c in KIT_COLS if channel_owner(c) is None]
    print("unowned channels:", missing)
