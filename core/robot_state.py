"""
Wanees — central robot state machine.

One object answers "what is the robot doing right now?" for every layer.
The state has two parts:

    activity   what the child and the robot are doing together
               (IDLE, INTERACTING, PLAYING, COMFORT_MODE, QUIET_MODE)
    voice      the momentary conversational phase on top of it
               (LISTENING, THINKING, SPEAKING) or None

`state` is the voice phase while one is active, otherwise the activity, so
the robot is always in exactly one of the published states. When a voice
phase ends the robot returns to the activity it was in — a game stays a game
after Wanees finishes a sentence.

Transitions are checked against a table; an illegal request is refused and
logged instead of leaving the robot in a contradictory state.
"""

from enum import Enum

from PySide6.QtCore import QObject, Signal

from core.log import log


class RobotState(str, Enum):
    STARTING = "STARTING"
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    THINKING = "THINKING"
    SPEAKING = "SPEAKING"
    INTERACTING = "INTERACTING"
    PLAYING = "PLAYING"
    COMFORT_MODE = "COMFORT_MODE"
    QUIET_MODE = "QUIET_MODE"
    ERROR = "ERROR"
    SHUTTING_DOWN = "SHUTTING_DOWN"


S = RobotState
ACTIVITIES = {S.IDLE, S.INTERACTING, S.PLAYING, S.COMFORT_MODE, S.QUIET_MODE}
VOICE_PHASES = {S.LISTENING, S.THINKING, S.SPEAKING}

# activity -> activities it may change to
_ACTIVITY_TRANSITIONS = {
    S.STARTING:     {S.IDLE, S.ERROR},
    S.IDLE:         {S.INTERACTING, S.PLAYING, S.COMFORT_MODE, S.QUIET_MODE},
    S.INTERACTING:  {S.IDLE, S.PLAYING, S.COMFORT_MODE, S.QUIET_MODE},
    S.PLAYING:      {S.IDLE, S.INTERACTING, S.COMFORT_MODE, S.QUIET_MODE},
    S.COMFORT_MODE: {S.IDLE, S.INTERACTING, S.QUIET_MODE, S.PLAYING},
    S.QUIET_MODE:   {S.IDLE, S.INTERACTING, S.COMFORT_MODE, S.PLAYING},
    S.ERROR:        {S.IDLE},
}


class RobotStateMachine(QObject):
    """Single source of truth for the robot's state. Lives on the UI thread."""

    state_changed = Signal(str, str)   # old, new (RobotState values)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._activity = S.STARTING
        self._voice = None
        self._last = S.STARTING

    # ── queries ──────────────────────────────────────────────────────
    @property
    def activity(self) -> RobotState:
        return self._activity

    @property
    def voice(self):
        return self._voice

    @property
    def state(self) -> RobotState:
        if self._activity in (S.STARTING, S.ERROR, S.SHUTTING_DOWN):
            return self._activity
        return self._voice or self._activity

    def is_quiet(self) -> bool:
        return self._activity == S.QUIET_MODE

    def can_speak(self, essential: bool = False) -> bool:
        """Quiet mode silences Wanees; only the child's own AAC voice passes."""
        if self._activity == S.SHUTTING_DOWN:
            return False
        return essential or self._activity != S.QUIET_MODE

    def can_listen(self) -> bool:
        return self._activity in ACTIVITIES and self._voice != S.SPEAKING

    # ── transitions ──────────────────────────────────────────────────
    def set_activity(self, new, reason: str = "") -> bool:
        new = RobotState(new)
        if new == self._activity:
            return True
        if self._activity == S.SHUTTING_DOWN:
            return False
        if new not in ACTIVITIES or new not in _ACTIVITY_TRANSITIONS.get(self._activity, ()):
            log(f"state: REFUSED {self._activity.value} -> {new.value} ({reason})")
            return False
        self._activity = new
        self._publish(reason)
        return True

    def set_voice(self, phase, reason: str = "") -> bool:
        """Enter LISTENING / THINKING / SPEAKING, or None to end the phase."""
        phase = RobotState(phase) if phase is not None else None
        if phase is not None and phase not in VOICE_PHASES:
            return False
        if self._activity not in ACTIVITIES:
            return False
        if phase == S.LISTENING and self._voice == S.SPEAKING:
            log("state: REFUSED LISTENING while SPEAKING")   # would hear itself
            return False
        if phase == self._voice:
            return True
        self._voice = phase
        self._publish(reason)
        return True

    def ready(self):
        """Startup finished."""
        if self._activity == S.STARTING:
            self._activity = S.IDLE
            self._publish("startup complete")

    def fail(self, reason: str):
        if self._activity != S.SHUTTING_DOWN:
            self._activity, self._voice = S.ERROR, None
            self._publish(reason)

    def recover(self):
        if self._activity == S.ERROR:
            self._activity = S.IDLE
            self._publish("recovered")

    def shutting_down(self):
        self._activity, self._voice = S.SHUTTING_DOWN, None
        self._publish("shutdown")

    def _publish(self, reason):
        new = self.state
        if new != self._last:
            old, self._last = self._last, new
            log(f"state: {old.value} -> {new.value}" + (f"  ({reason})" if reason else ""))
            self.state_changed.emit(old.value, new.value)


_machine = None


def get_state_machine() -> RobotStateMachine:
    global _machine
    if _machine is None:
        _machine = RobotStateMachine()
    return _machine
