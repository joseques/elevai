"""Software model of the hoist side of the elevator controller: a VVVF drive with a speed loop,
a distance-to-go speed profile from the motor encoder, door-zone vanes for the final leveling,
and the brake sequence. Like a real retrofit, it positions on the encoder and therefore does
not see rope stretch: that shows up as leveling error.

mode "vvvf": the drive stops the car and the brake only holds it (closes at zero speed).
mode "two_speed": the old two-speed AC machine common in Buenos Aires. It slows to the low
winding speed, and at the leveling vane the motor is cut and the brake drops: the brake stops
the car, so how far it slides depends on the brake."""
import math


class Drive:
    LOW_SPEED = 0.25          # m/s, low winding of a two-speed motor
    STOP_AHEAD = 0.075        # m before the floor where a two-speed controller cuts the motor (set at install)

    def __init__(self, hp, dt, mode="vvvf"):
        self.hp, self.dt, self.mode = hp, dt, mode
        v = lambda k: hp[k].value
        self.R, self.N, self.eta = v("sheave_radius"), v("gear_ratio"), v("gear_efficiency")
        self.vmax, self.acc, self.vlev = v("rated_speed"), v("accel"), v("leveling_speed")
        self.kt, self.imag = v("motor_torque_constant"), v("motor_magnetizing_current")
        self.state = "IDLE"; self.v_ref = 0.0; self.integ = 0.0; self.timer = 0.0; self.pre = 0.0
        self.torque = 0.0

    def start(self, target_y, y_now, theta, load_torque_est):
        self.target, self.y0, self.th0 = target_y, y_now, theta
        self.dir = 1 if target_y > y_now else -1
        self.pre = load_torque_est
        self.state, self.timer, self.integ, self.v_ref = "PRETORQUE", 0.0, 0.0, 0.0

    def step(self, bus, t, theta, omega, in_zone):
        """Returns (motor torque, motor current RMS, brake_on)."""
        self.timer += self.dt
        pos = self.y0 + self.R * (theta - self.th0)          # what the encoder believes
        brake = True
        if self.state == "IDLE":
            self.torque = 0.0
            bus.drive(t, "dir_up", 0); bus.drive(t, "dir_down", 0); bus.drive(t, "brake_release", 0)
            return 0.0, 0.0, True
        bus.drive(t, "dir_up", int(self.dir > 0)); bus.drive(t, "dir_down", int(self.dir < 0))
        if self.state == "PRETORQUE":
            v_target = 0.0
            brake = self.timer < 0.05          # lift the brake early: the coil needs ~0.3 s
            if self.timer > 0.45:
                self.state, self.timer = "RUN", 0.0
        elif self.state == "RUN":
            brake = False
            d = (self.target - pos) * self.dir
            v_target = min(self.vmax, math.sqrt(max(2 * self.acc * 0.85 * max(d - 0.03, 0.0), 0.0)))
            v_target = max(v_target, self.vlev if self.mode == "vvvf" else self.LOW_SPEED)
            if self.mode == "two_speed" and d < self.STOP_AHEAD:
                self.state, self.timer = "STOP", 0.0
            elif d < 0.03 or in_zone and d < 0.06:
                self.state, self.timer = "LEVEL", 0.0
        elif self.state == "LEVEL":
            brake = False
            v_target = self.vlev
            if in_zone and abs(self.target - pos) < 0.04 or self.timer > 4.0:
                self.state, self.timer = "STOP", 0.0
        elif self.state == "STOP":
            brake = self.timer > 0.15 or self.mode == "two_speed"
            v_target = 0.0
            if self.timer > 0.5:
                self.state = "IDLE"
        # jerk-limited ramp of the speed reference
        dv = self.acc * self.dt
        self.v_ref += max(-dv, min(dv, v_target - self.v_ref))
        w_ref = self.dir * self.v_ref / self.R * self.N
        w = omega * self.N
        e = w_ref - w
        if self.state != "PRETORQUE":
            self.integ += e * self.dt
        tau = self.pre + 2.2 * e + 9.0 * self.integ
        tau = max(-60.0, min(60.0, tau))
        if self.mode == "two_speed" and self.state == "STOP":
            tau, self.integ, self.v_ref = 0.0, 0.0, 0.0     # contactors open: the motor is off
        self.torque = tau
        bus.drive(t, "brake_release", int(not brake))
        current = math.sqrt(self.imag ** 2 + (tau / self.kt) ** 2)
        if self.mode == "two_speed" and self.state == "STOP":
            current = 0.0
        return tau, current, brake
