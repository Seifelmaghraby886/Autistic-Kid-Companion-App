"""Wanees starts conversations himself.

Three kinds of moments, all decided here and delivered by main.py through
ConversationEngine.ask():

  reminder  — before an appointment the parent entered:
              "Seif, at 6 o'clock you have the doctor. That is in 30 minutes."
  followup  — after it: "Seif, today you had the doctor. How did it go?"
              The child's answer is saved as the appointment's outcome.
  checkin   — morning "What will you do today?" (plus today's appointments)
              and evening "How was your day?". Answers are saved.

`due_actions()` is pure (time is passed in) so the timing is testable.
"""
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer

import database.db_manager as db
from core.log import log as _log

REMINDER_GRACE = timedelta(minutes=10)   # still remind up to 10 min after the start
FOLLOWUP_WINDOW = timedelta(hours=6)     # ask "how did it go" within 6 h
CHECKIN_WINDOW = timedelta(hours=4)

_TEXT = {
    "reminder": {
        "en": "{name}, at {time} you have {title}. That is in {mins} minutes.",
        "ar": "{name}، الساعة {time} عندك {title}. يعني بعد {mins} دقيقة.",
        "de": "{name}, um {time} hast du {title}. Das ist in {mins} Minuten.",
    },
    "reminder_now": {
        "en": "{name}, it is time for {title} now.",
        "ar": "{name}، دلوقتي ميعاد {title}.",
        "de": "{name}, jetzt ist es Zeit für {title}.",
    },
    "followup": {
        "en": "{name}, today you had {title}. How did it go?",
        "ar": "{name}، النهارده كان عندك {title}. كان عامل إزاي؟",
        "de": "{name}, heute hattest du {title}. Wie war es?",
    },
    "morning": {
        "en": "Good morning, {name}. What will you do today?",
        "ar": "صباح الخير يا {name}. هتعمل إيه النهارده؟",
        "de": "Guten Morgen, {name}. Was machst du heute?",
    },
    "morning_plan": {
        "en": "Good morning, {name}. Today you have {plan}. What else will you do today?",
        "ar": "صباح الخير يا {name}. النهارده عندك {plan}. وهتعمل إيه تاني النهارده؟",
        "de": "Guten Morgen, {name}. Heute hast du {plan}. Was machst du heute noch?",
    },
    "evening": {
        "en": "{name}, how was your day today?",
        "ar": "{name}، يومك كان عامل إزاي النهارده؟",
        "de": "{name}, wie war dein Tag heute?",
    },
}

_AND = {"en": " and ", "ar": " و", "de": " und "}
_AT = {"en": "{title} at {time}", "ar": "{title} الساعة {time}", "de": "{title} um {time}"}


def say_time(dt: datetime, lang: str) -> str:
    """Concrete, child-friendly clock time: '6 o'clock', '5:30'."""
    h = dt.hour % 12 or 12
    if dt.minute == 0:
        return {"en": f"{h} o'clock", "de": f"{h} Uhr"}.get(lang, str(h))
    return f"{h}:{dt.minute:02d}"


def _fmt(kind, lang, **kw):
    table = _TEXT[kind]
    return table.get(lang, table["en"]).format(**kw)


def _parse(iso):
    try:
        return datetime.fromisoformat(iso)
    except Exception:
        return None


def _hm(text, default):
    try:
        h, m = (int(x) for x in (text or default).split(":"))
        return h, m
    except Exception:
        h, m = (int(x) for x in default.split(":"))
        return h, m


def due_actions(child_id, now: datetime):
    """Everything Wanees should say right now, most time-critical first.

    Each action: {"kind", "text", "emoji", "title", "reminder_id"/"checkin"}.
    Nothing is marked as done here — the caller marks after delivering.
    """
    child = db.get_child(child_id) or {}
    lang = child.get("language", "en")
    name = (child.get("name") or "").split(" ")[0]
    details = db.get_child_details(child_id)
    name = (details.get("nickname") or "").split(",")[0].strip() or name
    actions = []

    for r in db.list_reminders(child_id, since=(now - timedelta(days=1)).isoformat()):
        due = _parse(r["due_at"])
        if due is None:
            continue
        before = timedelta(minutes=int(r["remind_before_min"] or 0))
        after = timedelta(minutes=int(r["ask_after_min"] or 0))
        if (not r["reminded_at"] and r["remind_before_min"]
                and due - before <= now < due + REMINDER_GRACE):
            mins = max(0, int((due - now).total_seconds() // 60))
            text = (_fmt("reminder_now", lang, name=name, title=r["title"]) if mins == 0 else
                    _fmt("reminder", lang, name=name, title=r["title"],
                         time=say_time(due, lang), mins=mins))
            actions.append({"kind": "reminder", "reminder_id": r["reminder_id"],
                            "text": text, "emoji": r["emoji"], "title": r["title"],
                            "time": due.strftime("%H:%M")})
        elif (r["ask_after_min"] and not r["followed_up_at"]
              and due + after <= now < due + after + FOLLOWUP_WINDOW):
            actions.append({"kind": "followup", "reminder_id": r["reminder_id"],
                            "text": _fmt("followup", lang, name=name, title=r["title"]),
                            "emoji": r["emoji"], "title": r["title"],
                            "time": due.strftime("%H:%M")})

    prefs = db.get_robot_prefs(child_id)
    if prefs.get("checkins_enabled", True):
        day = now.date().isoformat()
        asked = {c["kind"] for c in db.get_checkins(child_id, day)}
        for kind, key, default in (("morning", "morning_checkin", "08:00"),
                                   ("evening", "evening_checkin", "17:30")):
            h, m = _hm(prefs.get(key), default)
            start = now.replace(hour=h, minute=m, second=0, microsecond=0)
            if kind in asked or not (start <= now < start + CHECKIN_WINDOW):
                continue
            if kind == "morning":
                later = [r for r in db.list_reminders(child_id, since=now.isoformat())
                         if r["due_at"].startswith(day)]
                if later:
                    plan = _AND.get(lang, " and ").join(
                        _AT.get(lang, _AT["en"]).format(title=r["title"],
                                                        time=say_time(_parse(r["due_at"]), lang))
                        for r in later[:3])
                    text = _fmt("morning_plan", lang, name=name, plan=plan)
                else:
                    text = _fmt("morning", lang, name=name)
                emoji, title = "🌅", {"ar": "صباح الخير", "de": "Guten Morgen"}.get(lang, "Good morning")
            else:
                text = _fmt("evening", lang, name=name)
                emoji, title = "🌙", {"ar": "يومك كان إزاي؟", "de": "Wie war dein Tag?"}.get(
                    lang, "How was your day?")
            actions.append({"kind": "checkin", "checkin": kind, "text": text,
                            "emoji": emoji, "title": title, "time": ""})
    return actions


def roll_repeating(child_id, now: datetime):
    """Move finished daily/weekly reminders to their next date."""
    for r in db.list_reminders(child_id):
        if (r["repeat"] or "none") == "none":
            continue
        due = _parse(r["due_at"])
        if due is None:
            continue
        after = timedelta(minutes=int(r["ask_after_min"] or 0))
        if now < due + max(after, REMINDER_GRACE) + FOLLOWUP_WINDOW:
            continue
        step = timedelta(days=7 if r["repeat"] == "weekly" else 1)
        nxt = due
        while nxt + max(after, REMINDER_GRACE) + FOLLOWUP_WINDOW <= now:
            nxt += step
        db.update_reminder(r["reminder_id"], due_at=nxt.isoformat(timespec="minutes"),
                           reminded_at=None, followed_up_at=None, outcome=None)


def mark_delivered(child_id, action, now: datetime):
    """Record that an action was said, so it is not repeated."""
    stamp = now.isoformat(timespec="seconds")
    if action["kind"] == "reminder":
        db.update_reminder(action["reminder_id"], reminded_at=stamp)
        db.log_interaction(child_id, "reminder", f"{action['title']} at {action['time']}")
        return None
    if action["kind"] == "followup":
        db.update_reminder(action["reminder_id"], followed_up_at=stamp)
        rid, title = action["reminder_id"], action["title"]

        def save_outcome(answer):
            db.update_reminder(rid, outcome=answer[:300])
            db.log_interaction(child_id, "followup", f"{title}: {answer}")
        return save_outcome
    if action["kind"] == "checkin":
        cid = db.add_checkin(child_id, action["checkin"], action["text"],
                             day=now.date().isoformat())
        return lambda answer: db.answer_checkin(cid, answer[:500])
    return None


class CompanionScheduler(QObject):
    """Checks every 30 s and hands due moments to `deliver(action)`.

    deliver(action, mark) -> bool. To say it now, deliver calls mark(),
    which records it as done and returns the handler for the child's answer
    (or None), and returns True. Return False to try again on the next tick
    (e.g. Wanees is busy talking) — nothing is recorded then.
    """

    def __init__(self, child_id, deliver, parent=None):
        super().__init__(parent)
        self.child_id = child_id
        self._deliver = deliver
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)
        self._summary_checked = None

    def start(self):
        self._timer.start(30_000)
        QTimer.singleShot(8_000, self.tick)   # after the greeting has finished

    def stop(self):
        self._timer.stop()

    def tick(self, now: datetime = None):
        now = now or datetime.now()
        try:
            roll_repeating(self.child_id, now)
            actions = due_actions(self.child_id, now)
            # One moment per tick — never two questions back to back.
            if actions and self._deliver(
                    actions[0], lambda a=actions[0]: mark_delivered(self.child_id, a, now)):
                _log(f"companion: {actions[0]['kind']} — {actions[0]['text']}")
        except Exception as e:
            _log(f"companion tick failed: {e}")
        self._maybe_write_summary(now)

    def _maybe_write_summary(self, now):
        """Write today's parent summary once, after the configured time."""
        day = now.date().isoformat()
        if self._summary_checked == day:
            return
        prefs = db.get_robot_prefs(self.child_id)
        h, m = _hm(prefs.get("daily_summary_time"), "20:30")
        if now < now.replace(hour=h, minute=m, second=0, microsecond=0):
            return
        self._summary_checked = day
        if db.get_daily_summary(self.child_id, day):
            return
        import threading
        from core import daily_summary
        threading.Thread(target=daily_summary.write_summary,
                         args=(self.child_id, day), daemon=True).start()
