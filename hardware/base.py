"""
Wanees — robot hardware abstraction layer (HAL).

Everything above this layer (UI, interaction engine, games) talks to a
`RobotHardware` object and never to GPIO, serial ports or motor drivers.
That is what lets the whole operating system run on a Windows laptop with
the simulated backend and on the Raspberry Pi with the real one.

Safety contract every backend must honour:
  * `move()` does nothing unless motion is explicitly enabled for the backend.
  * speeds are clamped to [-1, 1] and every move has a bounded duration.
  * `stop()` and `emergency_stop()` are always safe to call, from any state.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

MAX_MOVE_SECONDS = 3.0  # a single command can never drive longer than this


@dataclass
class HardwareStatus:
    backend: str
    connected: bool = False
    motors_available: bool = False
    motion_enabled: bool = False
    sensors: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "backend": self.backend, "connected": self.connected,
            "motors_available": self.motors_available,
            "motion_enabled": self.motion_enabled,
            "sensors": dict(self.sensors), "notes": list(self.notes),
        }


def clamp(value, low=-1.0, high=1.0) -> float:
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return 0.0


class RobotHardware(ABC):
    """Interface for the physical body of the robot."""

    name = "abstract"

    @abstractmethod
    def connect(self) -> bool:
        """Open devices. Returns False (never raises) when hardware is absent."""

    @abstractmethod
    def shutdown(self) -> None:
        """Stop all motion and release every device."""

    @abstractmethod
    def status(self) -> HardwareStatus:
        ...

    @abstractmethod
    def move(self, linear: float, angular: float, duration_s: float = 0.5) -> bool:
        """Drive: linear/angular in [-1, 1]. Returns True if the command ran."""

    @abstractmethod
    def stop(self) -> None:
        ...

    @abstractmethod
    def read_sensors(self) -> dict:
        """Latest sensor readings; a missing sensor is reported as None."""

    def emergency_stop(self) -> None:
        self.stop()

    # Named, bounded body gestures built on move(); backends may override.
    GESTURES = {
        "wiggle": [(0.0, 0.35, 0.25), (0.0, -0.35, 0.5), (0.0, 0.35, 0.25)],
        "nod_forward": [(0.2, 0.0, 0.3), (-0.2, 0.0, 0.3)],
        "turn_left": [(0.0, 0.4, 0.6)],
        "turn_right": [(0.0, -0.4, 0.6)],
    }

    def gesture(self, name: str) -> bool:
        steps = self.GESTURES.get(name)
        if not steps:
            return False
        ok = True
        for linear, angular, seconds in steps:
            ok = self.move(linear, angular, seconds) and ok
        self.stop()
        return ok
