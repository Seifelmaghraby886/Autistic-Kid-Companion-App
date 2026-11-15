"""
Wanees — interaction controller (the central interaction system).

This is where a child's choice becomes the robot's behaviour. A picture card
is tapped anywhere in the OS and exactly one thing happens, in this order:

    1. the selection is interpreted locally (aac.interpreter — offline, instant)
    2. it is logged for the parent and added to the conversation memory
    3. the robot state changes if needed (quiet mode, stop everything)
    4. Wanees answers out loud and his face changes
    5. when he has finished speaking, the requested activity opens

No UI code speaks, logs or navigates on its own for AAC — it calls
`select()` and listens to the signals below.
"""

from PySide6.QtCore import QObject, Signal

import database.db_manager as db
from aac import store
from aac.interpreter import AACInterpreter
from core.log import log
from core.robot_state import RobotState, get_state_machine


class InteractionController(QObject):
    navigate_requested = Signal(str)       # open an activity ("games", "calm", …)
    said = Signal(str)                     # the child's message, for display
    replied = Signal(str, str)             # Wanees's line, face expression
    followups_changed = Signal(object)     # list of card dicts to offer next ([] = none)
    offer_changed = Signal(bool)           # a yes/no question is waiting
    parent_needed = Signal(str)            # show "calling a grown-up" + log it
    quiet_changed = Signal(bool)

    def __init__(self, child_id, engine=None, parent=None):
        super().__init__(parent)
        self.child_id = child_id
        self.engine = engine               # ConversationEngine (may be None in tests)
        self._child = db.get_child(child_id) or {}
        self.lang = self._child.get("language", "en")
        self.interpreter = AACInterpreter(self.lang)
        self._states = get_state_machine()

    # ── the child chose a card ───────────────────────────────────────
    def select(self, key: str, custom: dict = None):
        result = self.interpreter.interpret(key, self._child, custom)
        if not result.reply and not result.said:
            return None
        log(f"aac: {result.key!r} -> action={result.action or 'none'}")

        # parent-visible record + conversation memory
        try:
            db.log_interaction(self.child_id, "aac", result.said)
            if result.feeling:
                db.log_emotion(self.child_id, result.feeling, 1.0,
                               source="aac", action=f"card_{result.key}")
        except Exception:
            pass
        try:
            from core.child_context import get_context
            if result.feeling:
                get_context().record_emotion(result.feeling, source="aac")
        except Exception:
            pass
        if self.engine is not None:
            self.engine.note_exchange(result.said, result.reply)

        self.said.emit(result.said)
        self.offer_changed.emit(False)
        action = result.action
        then = None

        # state changes happen BEFORE speaking so nothing else makes a sound
        if action == "quiet":
            self.enter_quiet()
        elif action == "stop_all":
            self.stop_everything()
        elif action == "alert_parent":
            self._alert_parent(result.said)
        elif key not in ("yes", "no") and self._states.is_quiet():
            self.leave_quiet()             # the child chose to engage again

        if action.startswith("navigate:"):
            dest = action.split(":", 1)[1]
            then = lambda d=dest: self.navigate_requested.emit(d)
        elif action == "listen" and self.engine is not None:
            then = self.engine.listen_now
        elif action == "repeat":
            self._repeat_slowly()
            return result

        self._speak(result.reply, result.expression, result.tts_style,
                    result.essential, then)
        cards = [store.card_dict(k, self.interpreter.lang) for k in result.followups]
        self.followups_changed.emit(cards)
        return result

    # ── Wanees offers something; the child answers with yes / no ─────
    def offer(self, dest: str, expression="happy") -> bool:
        """Ask a gentle yes/no question. Never forces the activity."""
        if self._states.is_quiet():
            return False                   # the child asked for quiet — don't ask
        line = self.interpreter.make_offer(dest)
        if not line:
            return False
        self._speak(line, expression, "soft", False, None)
        self.followups_changed.emit([])
        self.offer_changed.emit(True)
        return True

    # ── quiet mode / stop ────────────────────────────────────────────
    def enter_quiet(self):
        from audio.audio_manager import get_audio
        self._states.set_activity(RobotState.QUIET_MODE, "child asked for quiet")
        get_audio().set_quiet(True)
        self.quiet_changed.emit(True)

    def leave_quiet(self):
        from audio.audio_manager import get_audio
        get_audio().set_quiet(False)
        if self._states.is_quiet():
            self._states.set_activity(RobotState.IDLE, "quiet ended")
        self.quiet_changed.emit(False)

    def stop_everything(self):
        """Silence all sound and halt the body — the child said stop."""
        from audio.audio_manager import get_audio
        get_audio().stop_all()
        try:
            from audio.sound_garden import stop_sound
            stop_sound()
        except Exception:
            pass
        try:
            from hardware import get_hardware
            get_hardware().stop()
        except Exception:
            pass

    # ── helpers ──────────────────────────────────────────────────────
    def _alert_parent(self, message):
        try:
            db.log_emotion(self.child_id, "needs_parent", 1.0,
                           source="aac", action="parent_alert")
            db.log_interaction(self.child_id, "parent_alert", message)
        except Exception:
            pass
        self.parent_needed.emit(message)

    def _repeat_slowly(self):
        last = getattr(self.engine, "_last_reply", "") if self.engine else ""
        line = last or {"en": "I am here with you.", "ar": "أنا معاك."}.get(
            self.interpreter.lang, "I am here with you.")
        self._speak(line, "thinking", "very_slow", True, None)

    def _speak(self, text, expression, style, essential, then):
        self.replied.emit(text, expression)
        if self.engine is not None:
            self.engine.say(text, expression=expression, style=style,
                            essential=essential, then=then, reason="aac")
            return
        try:                                # no engine (a tool screen / tests)
            from speech.tts_engine import speak, mood_for
            speak(text, self.child_id, style=style, essential=essential,
                  mood=mood_for(expression))
        except Exception:
            pass
        if then:
            then()
