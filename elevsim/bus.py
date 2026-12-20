"""Wires between the elevator's own parts. The kit taps wires; it can never drive them."""
from collections import defaultdict


class Bus:
    def __init__(self):
        self._v = {}
        self._log = defaultdict(list)   # wire -> [(t, value)] edges only

    def drive(self, t, wire, value):
        if self._v.get(wire) != value:
            self._v[wire] = value
            self._log[wire].append((t, value))

    def read(self, wire, default=None):
        return self._v.get(wire, default)

    def tap(self):
        return Tap(self)


class Tap:
    """Read-only view handed to the external kit (galvanically isolated taps in hardware)."""

    def __init__(self, bus):
        self._bus = bus

    def read(self, wire, default=None):
        return self._bus.read(wire, default)
