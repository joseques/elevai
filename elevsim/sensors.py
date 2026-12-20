"""Physical sensors. Kit sensors are clamped/stuck on from outside; they observe, never act."""
import math


class ClampCurrent:
    """Clamp-on current meter around the door-motor supply cable."""
    def __init__(self, rng, noise, lpf_hz, dt):
        self.rng, self.noise = rng, noise
        self.alpha = dt / (dt + 1 / (2 * math.pi * lpf_hz)); self.y = 0.0

    def read(self, i_true):
        self.y += self.alpha * (i_true - self.y)
        return self.y + self.noise * self.rng.standard_normal()


class HangerAccelerometer:
    """MEMS accelerometer stuck on the car-door hanger, axis along the door travel."""
    def __init__(self, rng, noise):
        self.rng, self.noise = rng, noise

    def read(self, a_door, roughness):
        return a_door + roughness + self.noise * self.rng.standard_normal()
