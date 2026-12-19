"""Wanees automated tests. Run:  py -3.11 -m unittest discover -s tests -v

Every test runs against a throw-away database (WANEES_DB) and the simulated
robot body, with Qt in offscreen mode — no real child data is touched, no
window opens, nothing physical can move.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_tmp = tempfile.mkdtemp(prefix="wanees_test_")
os.environ["WANEES_DB"] = os.path.join(_tmp, "test.db")
os.environ["WANEES_MODE"] = "dev"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")      # silent mixer for tests


def make_child(lang="ar", name="Tester", level="short_sentences", consent=True):
    import database.db_manager as db
    parents = db.get_all_parents()
    pid = parents[0]["parent_id"] if parents else db.create_parent("Parent", "mother", "1234")
    cid = db.create_child(pid, name, 7, language=lang, communication_level=level)
    if consent:
        # privacy switches start OFF; most tests act as if the parent agreed
        from ui.consent_dialog import record_consent
        record_consent(cid, {"microphone_enabled": True, "cloud_ai_enabled": True,
                             "camera_enabled": True, "remember_conversations": True})
    return cid


# test_ui replaces tts_engine.speak with a recorder for the whole run; tests
# of the voice itself use the real function kept here.
from speech import tts_engine as _tts_engine  # noqa: E402
REAL_SPEAK = _tts_engine.speak
