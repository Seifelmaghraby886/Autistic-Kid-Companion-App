"""
Simulated robot body — the default on Windows and on any machine that is not
the robot. It keeps a virtual pose and a command history so the rest of the
system (and the tests) can verify what *would* have happened, while nothing
physical ever moves.
"""

import math
import time

from core.log import log
from hardware.base import (MAX_MOVE_SECONDS, HardwareStatus, RobotHardware,
                           clamp)


class SimulatedHardware(RobotHardware):
    name = "simulated"

    def __init__(self, note: str = ""):
        self._connected = False
        self._notes = [note] if note else []
        self.x = self.y = self.heading = 0.0
        self.history = []          # [(timestamp, command, args)]
        self._sensors = {"distance_cm": 120.0, "bumper": False, "battery_pct": 100}

    def connect(self) -> bool:
        self._connected = True
        log("hardware: SIMULATED body connected (no physical movement)")
        return True

    def shutdown(self) -> None:
        self.stop()
        self._connected = False

    def status(self) -> HardwareStatus:
        return HardwareStatus(
            backend=self.name, connected=self._connected,
            motors_available=True, motion_enabled=True,
            sensors=dict(self._sensors),
            notes=["Simulation only — no motors are driven."] + self._notes,
        )

    def move(self, linear, angular, duration_s=0.5) -> bool:
        if not self._connected:
            return False
        linear, angular = clamp(linear), clamp(angular)
        duration_s = clamp(duration_s, 0.0, MAX_MOVE_SECONDS)
        # Simple unicycle model, 0.3 m/s and 90 deg/s at full scale.
        self.heading += angular * math.radians(90) * duration_s
        self.x += math.cos(self.heading) * linear * 0.3 * duration_s
        self.y += math.sin(self.heading) * linear * 0.3 * duration_s
        self.history.append((time.time(), "move", (linear, angular, duration_s)))
        log(f"hardware[sim]: move linear={linear:+.2f} angular={angular:+.2f} "
            f"for {duration_s:.2f}s -> pose=({self.x:.2f}, {self.y:.2f})")
        return True

    def stop(self) -> None:
        self.history.append((time.time(), "stop", ()))

    def read_sensors(self) -> dict:
        return dict(self._sensors)

    # test / demo helper
    def set_sensor(self, key, value):
        self._sensors[key] = value
