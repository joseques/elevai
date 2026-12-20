"""Software model of the door operator's own controller (SIDOOR-style behaviour).

Reads: cmd_open, cmd_close, light_curtain (from the car controller) and its own encoder.
Drives: relay outputs door_opened, door_closed (safety-chain contact), obstacle.
"""
import math


class DoorController:
    def __init__(self, p, ppr, dt):
        self.p, self.dt = p, dt
        self.R = p["pulley_radius"].value
        self.kt = p["torque_constant"].value
        self.tick = 2 * math.pi / (4 * ppr)
        self.state = "CLOSED"
        self.v_ref = 0.0
        self.integ = 0.0
        self.limit_timer = 0.0
        self.prev_pos = 0.0
        self.reversals = 0

    def _profile(self, pos, target, vmax):
        p = self.p
        dist = abs(target - pos)
        a = p["accel"].value
        v = min(vmax, math.sqrt(2 * a * max(dist - p["slow_zone"].value, 0.0)) + p["slow_speed_end"].value)
        if dist < p["slow_zone"].value:
            v = p["slow_speed_end"].value
        # rate-limit the reference (acceleration ramp)
        v_target = math.copysign(v, target - pos)
        dv = a * self.dt
        self.v_ref += max(-dv, min(dv, v_target - self.v_ref))
        return self.v_ref

    def step(self, t, bus, theta):
        p, stroke = self.p, self.p["stroke"].value
        pos = round(theta / self.tick) * self.tick * self.R        # encoder-quantised
        vel = (pos - self.prev_pos) / self.dt; self.prev_pos = pos
        cmd_open, cmd_close = bus.read("cmd_open", 0), bus.read("cmd_close", 0)
        lc = bus.read("light_curtain", 0)

        if cmd_open and self.state in ("CLOSED", "CLOSING"):
            self.state, self.integ = "OPENING", 0.0
        if cmd_close and not cmd_open and self.state in ("OPEN",):
            self.state, self.integ = "CLOSING", 0.0
        if self.state == "CLOSING" and lc:
            self.state, self.integ = "OPENING", 0.0; self.reversals += 1

        F = 0.0
        if self.state == "OPENING":
            vr = self._profile(pos, stroke, p["max_speed_open"].value)
            F = self._pi(vr, vel, limit=p["max_torque"].value / self.R)   # M3 rated torque
            if pos >= stroke - 0.003: self.state = "OPEN"
        elif self.state == "CLOSING":
            vr = self._profile(pos, 0.0, p["max_speed_close"].value)
            lim = p["max_close_force"].value
            F = self._pi(vr, vel, limit=lim)
            if abs(F) >= lim * 0.98 and abs(vel) < 0.5 * abs(vr):
                self.limit_timer += self.dt
            else:
                self.limit_timer = 0.0
            if self.limit_timer > p["obstacle_time"].value:
                self.state, self.integ, self.limit_timer = "OPENING", 0.0, 0.0
                self.reversals += 1
                bus.drive(t, "obstacle", 1)
            if pos <= 0.002: self.state = "CLOSED"
        if self.state == "OPEN":
            self.v_ref = 0.0; F = p["idle_force_open"].value
        elif self.state == "CLOSED":
            self.v_ref = 0.0; F = -p["idle_force_close"].value

        bus.drive(t, "door_opened", int(self.state == "OPEN"))
        if self.state != "CLOSING": bus.drive(t, "obstacle", 0)
        torque = F * self.R
        return torque, torque / self.kt   # torque at pulley, motor current

    def _pi(self, vr, v, limit):
        e = vr - v
        self.integ += e * self.dt
        F = 900.0 * e + 2500.0 * self.integ + 15.0 * math.copysign(1, vr) + 30.0 * vr
        if abs(F) > limit:
            self.integ -= e * self.dt   # anti-windup
            F = math.copysign(limit, F)
        return F
