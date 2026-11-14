"""
Real robot body for the Raspberry Pi.

Nothing here is hard-wired: every pin comes from config/hardware_config.json,
which ships with all pins set to null. Until the builder of the robot fills in
the wiring AND sets "motion_enabled": true, this backend refuses to drive and
reports exactly what is missing — it never guesses a pin.

Supported drive: a differential base on an H-bridge (L298N / TB6612 style),
driven through gpiozero (the GPIO library shipped with Raspberry Pi OS and
the one that supports the Pi 5's RP1 chip through lgpio).
"""

import json
import threading
import time
from pathlib import Path

from core.log import log
from hardware.base import (MAX_MOVE_SECONDS, HardwareStatus, RobotHardware,
                           clamp)

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "hardware_config.json"


def load_hardware_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _pins_ready(motor_cfg: dict) -> bool:
    return all(isinstance(motor_cfg.get(k), int) for k in ("forward_pin", "backward_pin"))


class PiHardware(RobotHardware):
    name = "raspberry-pi"

    def __init__(self):
        self._cfg = load_hardware_config()
        self._left = self._right = None
        self._distance = None
        self._bumper = None
        self._connected = False
        self._notes = []
        self._lock = threading.Lock()

    # ── lifecycle ────────────────────────────────────────────────────
    def connect(self) -> bool:
        drive = self._cfg.get("drive", {})
        left_cfg, right_cfg = drive.get("left_motor", {}), drive.get("right_motor", {})
        try:
            import gpiozero
        except Exception as e:
            self._notes.append(f"gpiozero is not available ({e}).")
            return False

        if _pins_ready(left_cfg) and _pins_ready(right_cfg):
            try:
                self._left = gpiozero.Motor(
                    left_cfg["forward_pin"], left_cfg["backward_pin"],
                    enable=left_cfg.get("enable_pin"), pwm=True)
                self._right = gpiozero.Motor(
                    right_cfg["forward_pin"], right_cfg["backward_pin"],
                    enable=right_cfg.get("enable_pin"), pwm=True)
            except Exception as e:
                self._notes.append(f"Motor driver did not initialise: {e}")
                self._left = self._right = None
        else:
            self._notes.append("Motor pins are not set in config/hardware_config.json "
                               "— movement is disabled.")

        sensors = self._cfg.get("sensors", {})
        dist = sensors.get("distance", {})
        if isinstance(dist.get("trigger_pin"), int) and isinstance(dist.get("echo_pin"), int):
            try:
                self._distance = gpiozero.DistanceSensor(
                    echo=dist["echo_pin"], trigger=dist["trigger_pin"], max_distance=2.0)
            except Exception as e:
                self._notes.append(f"Distance sensor did not initialise: {e}")
        bump = sensors.get("bumper", {})
        if isinstance(bump.get("pin"), int):
            try:
                self._bumper = gpiozero.Button(bump["pin"])
            except Exception as e:
                self._notes.append(f"Bumper did not initialise: {e}")

        self._connected = True
        log(f"hardware: Raspberry Pi body connected "
            f"(motors={'yes' if self._left else 'no'}, "
            f"motion_enabled={self._motion_enabled()})")
        return True

    def shutdown(self) -> None:
        self.stop()
        for dev in (self._left, self._right, self._distance, self._bumper):
            try:
                if dev is not None:
                    dev.close()
            except Exception:
                pass
        self._left = self._right = self._distance = self._bumper = None
        self._connected = False

    # ── state ────────────────────────────────────────────────────────
    def _motion_enabled(self) -> bool:
        return bool(self._cfg.get("motion_enabled", False)) and self._left is not None

    def status(self) -> HardwareStatus:
        return HardwareStatus(
            backend=self.name, connected=self._connected,
            motors_available=self._left is not None,
            motion_enabled=self._motion_enabled(),
            sensors=self.read_sensors(), notes=list(self._notes),
        )

    def read_sensors(self) -> dict:
        out = {"distance_cm": None, "bumper": None, "battery_pct": None}
        try:
            if self._distance is not None:
                out["distance_cm"] = round(self._distance.distance * 100, 1)
            if self._bumper is not None:
                out["bumper"] = bool(self._bumper.is_pressed)
        except Exception:
            pass
        return out

    # ── motion ───────────────────────────────────────────────────────
    def move(self, linear, angular, duration_s=0.5) -> bool:
        if not self._motion_enabled():
            return False
        linear, angular = clamp(linear), clamp(angular)
        duration_s = clamp(duration_s, 0.0, MAX_MOVE_SECONDS)
        limit = clamp(self._cfg.get("drive", {}).get("max_speed", 0.4), 0.0, 1.0)

        # Obstacle guard: never drive forward into something close.
        min_cm = self._cfg.get("safety", {}).get("min_forward_distance_cm", 25)
        sensors = self.read_sensors()
        if linear > 0 and (sensors.get("bumper") or
                           (sensors.get("distance_cm") is not None
                            and sensors["distance_cm"] < min_cm)):
            log("hardware: forward move refused — obstacle in front")
            self.stop()
            return False

        left = clamp(linear - angular) * limit
        right = clamp(linear + angular) * limit
        with self._lock:
            try:
                self._drive(self._left, left)
                self._drive(self._right, right)
                time.sleep(duration_s)
            finally:
                self.stop()
        return True

    @staticmethod
    def _drive(motor, value):
        if value > 0:
            motor.forward(value)
        elif value < 0:
            motor.backward(-value)
        else:
            motor.stop()

    def stop(self) -> None:
        for motor in (self._left, self._right):
            try:
                if motor is not None:
                    motor.stop()
            except Exception:
                pass
