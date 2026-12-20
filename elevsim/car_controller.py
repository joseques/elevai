"""Software model of the elevator (car) controller: calls, travel, door commands.
It is the one that drives cmd_open / cmd_close / floor / direction on the bus,
like the relay panel of an old elevator does."""


class CarController:
    def __init__(self, n_floors, rng):
        self.n, self.rng, self.floor = n_floors, rng, 0

    def next_trip(self):
        dest = int(self.rng.integers(self.n))
        while dest == self.floor:
            dest = int(self.rng.integers(self.n))
        travel = 3.0 + 2.2 * abs(dest - self.floor)
        direction = 1 if dest > self.floor else -1
        self.floor = dest
        return dest, direction, travel

    def dwell(self):
        return float(self.rng.uniform(2.0, 4.0))
