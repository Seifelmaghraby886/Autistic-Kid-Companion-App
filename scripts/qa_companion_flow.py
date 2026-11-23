"""QA: reminders, follow-ups, check-ins and parent screens, end to end.

Runs the real main window offscreen on a COPY of database/wanees.db (the
real file is only migrated, never written with test data). Speech output
is captured instead of played.

Run: py -3.11 scripts/qa_companion_flow.py
"""
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import database.db_manager as db  # noqa: E402  (migrates the real DB, like a normal start)

work = Path(tempfile.mkdtemp())
shutil.copy(db.DB_PATH, work / "wanees.db")
real_rows = {t: db.get_connection().execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ("children", "chat_logs", "child_facts")}
db.DB_PATH = work / "wanees.db"

from PySide6.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])

PASS = FAIL = 0


def check(label, cond, detail=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("OK    " if cond else "FAIL  ") + label + ("" if cond else f"  {detail}"))


def pump(ms):
    import time
    end = time.time() + ms / 1000
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


check("migration: care tables exist",
      {"child_details", "reminders", "checkins", "daily_summaries"} <=
      {r[0] for r in db.get_connection().execute(
          "SELECT name FROM sqlite_master WHERE type='table'")})
check("migration: existing data kept",
      all(db.get_connection().execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == n
          for t, n in real_rows.items()), str(real_rows))

import main  # noqa: E402

spoken = []
import speech.tts_engine as tts  # noqa: E402
tts.speak = lambda text, *a, **k: spoken.append(text)

win = main.WaneesMainWindow()
pump(9000)
check("boot lands on the home screen", type(win._current_screen).__name__ == "WaneesShell",
      type(win._current_screen).__name__)
check("companion scheduler running", win._companion is not None)

cid = win._child_id
db.update_robot_prefs(cid, checkins_enabled=False)
engine = win._conversation
engine._started = True

asked = []
real_ask = engine.ask
engine.ask = lambda text, on_answer=None, **k: (asked.append((text, on_answer)),
                                                 real_ask(text, on_answer, **k))

due = datetime.now() + timedelta(minutes=20)
rid = db.add_reminder(cid, "the doctor appointment", due, emoji="🩺",
                      remind_before_min=30, ask_after_min=60)

engine._speaking = True                      # Wanees is mid-sentence
win._companion.tick()
check("waits while Wanees is talking", not asked)
engine._speaking = False
from core.auto_listening_engine import ListenState  # noqa: E402
engine._auto.set_state(ListenState.LISTENING)
win._companion.tick()
check("reminder spoken", asked and "doctor appointment" in asked[0][0],
      str(asked[:1]))
check("reminder marked as said", bool(db.get_reminder(rid)["reminded_at"]))
check("picture card shown", win._reminder_card is not None and win._reminder_card.isVisible())
pump(500)
asked.clear()
engine._speaking = False
engine._auto.set_state(ListenState.LISTENING)
win._companion.tick()
check("reminder not repeated", not asked)

# follow-up: pretend the appointment was 70 minutes ago
db.update_reminder(rid, due_at=(datetime.now() - timedelta(minutes=70)).isoformat(timespec="minutes"))
engine._speaking = False
engine._auto.set_state(ListenState.LISTENING)
win._companion.tick()
check("follow-up asked (in the child's language)",
      asked and "doctor appointment" in asked[-1][0] and asked[-1][1] is not None,
      str(asked[-1:]))
engine._think = lambda text: None            # no network in tests
engine._auto.set_state(ListenState.LISTENING)
engine._on_heard("It was good, the doctor was nice")
check("child's answer saved as the outcome",
      db.get_reminder(rid)["outcome"] == "It was good, the doctor was nice",
      str(db.get_reminder(rid)["outcome"]))

# parent screens
win._show_care("reminders")
pump(600)
care = win._current_screen
check("care screen opens", type(care).__name__ == "ParentCareScreen")
care.r_title.setText("swimming")
from PySide6.QtCore import QDate  # noqa: E402
care.r_date.setDate(QDate.currentDate().addDays(1))
care.add_reminder()
check("parent adds a reminder", any(r["title"] == "swimming" for r in db.list_reminders(cid)))
care.details_form.set_answers({**care.details_form.answers(), "pets": "a cat called Lulu"})
care.save_details()
check("parent saves profile answers", db.get_child_details(cid).get("pets") == "a cat called Lulu")
db.update_robot_prefs(cid, cloud_ai_enabled=False)
care.write_today()
pump(3000)
check("daily summary written", bool(db.get_daily_summary(cid, datetime.now().date().isoformat())))
check("summary mentions the outcome",
      "the doctor was nice" in (db.get_daily_summary(cid, datetime.now().date().isoformat()) or {}).get("text", ""))

from ai.prompt_builder import build_system_prompt  # noqa: E402
p = build_system_prompt(db.get_child(cid), db.get_child_preferences(cid),
                        db.get_ai_memory(cid), "calm", "home", "none")
check("prompt uses the parent's answers", "cat called Lulu" in p)

for a in ("_face_input", "_emotion_monitor", "_conversation"):
    e = getattr(win, a, None)
    if e:
        try:
            e.shutdown()
        except Exception:
            pass
print(f"\nPASS {PASS}  FAIL {FAIL}", flush=True)
os._exit(1 if FAIL else 0)
