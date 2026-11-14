"""
Wanees hardware layer. Use `get_hardware()` — never import a backend directly.

    dev mode   -> SimulatedHardware (always; nothing physical can move)
    robot mode -> PiHardware when it connects, otherwise SimulatedHardware
                  carrying a note that explains what is missing.

Set WANEES_HARDWARE=sim to force the simulator even on the robot.
"""

import os

from core import platform_info
from core.log import log
from hardware.base import HardwareStatus, RobotHardware

_hardware = None


def get_hardware() -> RobotHardware:
    global _hardware
    if _hardware is not None:
        return _hardware

    from hardware.simulated import SimulatedHardware
    force_sim = os.environ.get("WANEES_HARDWARE", "").lower() in ("sim", "simulated")

    if platform_info.is_robot() and not force_sim:
        try:
            from hardware.pi_hardware import PiHardware
            real = PiHardware()
            if real.connect():
                _hardware = real
                return _hardware
            note = "; ".join(real.status().notes) or "robot hardware unavailable"
        except Exception as e:  # a HAL failure must never stop the companion
            note = f"robot hardware failed to load: {e}"
        log(f"hardware: falling back to the simulator — {note}")
        _hardware = SimulatedHardware(note)
    else:
        _hardware = SimulatedHardware()
    _hardware.connect()
    return _hardware


def shutdown_hardware() -> None:
    global _hardware
    if _hardware is not None:
        try:
            _hardware.shutdown()
        except Exception:
            pass
        _hardware = None


__all__ = ["get_hardware", "shutdown_hardware", "RobotHardware", "HardwareStatus"]
