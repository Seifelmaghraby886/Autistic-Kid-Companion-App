"""
Wanees — platform detection.

The same code base runs in two modes:

    dev    Windows / desktop Linux / macOS. Hardware is simulated, the window
           is resizable, nothing physical ever moves.
    robot  Raspberry Pi inside the robot. Kiosk full-screen, real camera /
           microphone / speakers, and (only when configured) real motors.

The mode is detected from the machine and can be forced with the
WANEES_MODE environment variable ("dev" or "robot") for testing.
"""

import os
import platform
import sys
from functools import lru_cache
from pathlib import Path

DEV = "dev"
ROBOT = "robot"


@lru_cache(maxsize=1)
def pi_model() -> str:
    """Raspberry Pi model string ("Raspberry Pi 5 Model B Rev 1.0"), else ""."""
    for path in ("/proc/device-tree/model", "/sys/firmware/devicetree/base/model"):
        try:
            text = Path(path).read_text(errors="ignore").strip("\x00\n ")
            if "raspberry pi" in text.lower():
                return text
        except OSError:
            continue
    return ""


def is_raspberry_pi() -> bool:
    return bool(pi_model())


def mode() -> str:
    forced = os.environ.get("WANEES_MODE", "").strip().lower()
    if forced in (DEV, ROBOT):
        return forced
    return ROBOT if is_raspberry_pi() else DEV


def is_robot() -> bool:
    return mode() == ROBOT


def summary() -> dict:
    """Facts for the parent 'system status' page and the log header."""
    return {
        "mode": mode(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "pi_model": pi_model() or "not a Raspberry Pi",
    }
