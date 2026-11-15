"""UI tests — Qt offscreen, simulated body, speech replaced by a recorder."""
import unittest

import tests  # noqa: F401
from tests import make_child

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import database.db_manager as db

app = QApplication.instance() or QApplication([])
SPOKEN = []


def _silence_speech():
    """Replace real TTS (network + speakers) with a recorder."""
    from speech import tts_engine
    tts_engine.speak = lambda text, *a, **k: SPOKEN.append(text)
    tts_engine.stop_speaking = lambda: None


_silence_speech()


def _reset_robot():
    from audio.audio_manager import get_audio
    from core.robot_state import RobotState, get_state_machine
    sm = get_state_machine()
    sm.ready()
    get_audio().set_quiet(False)
    if sm.activity != RobotState.IDLE:
        sm._activity = RobotState.IDLE
    sm._voice = None


class FaceTests(unittest.TestCase):
    def test_all_expressions_paint_at_several_sizes(self):
        from ui.robot_face import _EXPR, RobotFace, canonical
        for size in ((320, 200), (800, 480), (1920, 1080)):
            f = RobotFace(animation_level="off")
            f.resize(*size)
            for name in _EXPR:
                f.set_expression(name)
                self.assertFalse(f.grab().isNull())
        self.assertEqual(canonical("anger"), "comfort")       # never mirrors distress
        self.assertEqual(canonical("nonsense"), "neutral")

    def test_expression_changes_ease_instead_of_jumping(self):
        from ui.robot_face import RobotFace
        f = RobotFace(animation_level="normal")
        f.set_expression("calm"); f._cur = dict(f._tgt)
        before = f._cur["mouth"]
        f.set_expression("sad")
        f._tick()
        after_one_frame = f._cur["mouth"]
        self.assertLess(after_one_frame, before)
        self.assertGreater(after_one_frame, f._tgt["mouth"])  # not there yet: smooth
        for _ in range(120):
            f._tick()
        self.assertAlmostEqual(f._cur["mouth"], f._tgt["mouth"], places=2)

    def test_animation_off_has_no_idle_motion(self):
        from ui.robot_face import RobotFace
        f = RobotFace(animation_level="off")
        f.set_expression("happy")
        snapshot = dict(f._cur)
        for _ in range(50):
            f._tick()
        self.assertEqual(f._cur, snapshot)
        self.assertEqual(f._blink, 0.0)


class ShellTests(unittest.TestCase):
    def setUp(self):
        _reset_robot()
        from core.interaction import InteractionController
        from tests.test_core import FakeEngine
        from ui.shell import WaneesShell
        self.cid = make_child("ar")
        self.eng = FakeEngine()
        self.ia = InteractionController(self.cid, self.eng)
        self.shell = WaneesShell(self.cid, None, self.ia)
        self.shell.resize(1280, 800)
        self.nav = []
        self.shell.navigate.connect(self.nav.append)

    def test_home_row_is_six_fixed_cards_with_break_first(self):
        keys = self.shell.card_keys()
        self.assertEqual(len(keys), 6)
        self.assertEqual(keys[0], "break")
        self.assertEqual(keys[-1], "_talk")
        self.assertEqual(self.shell.layoutDirection(), Qt.RightToLeft)   # Arabic

    def test_never_more_than_six_choices_anywhere(self):
        from aac import vocabulary as v
        for cat, *_ in v.CATEGORIES:
            page = 0
            seen = []
            while True:
                self.shell.show_category(cat, page)
                keys = self.shell.card_keys()
                self.assertLessEqual(len(keys), 6, cat)
                self.assertEqual(keys[0], "_back")
                seen += [k for k in keys if not k.startswith("_")]
                if "_more" not in keys:
                    break
                page += 1
            self.assertEqual(sorted(seen), sorted(c.key for c in v.cards_in(cat)))  # none lost

    def test_tapping_cards_drives_the_robot(self):
        self.shell._on_card("_cat:feelings")
        self.assertIn("sad", self.shell.card_keys())
        self.shell._on_card("sad")
        self.assertEqual(self.shell._face.expression(), "comfort")
        self.assertEqual(self.shell.card_keys(), ["_back", "talk", "music", "break"])
        self.shell._on_card("music")
        self.assertEqual(self.nav, ["music"])

    def test_offer_shows_only_yes_and_no(self):
        self.ia.offer("calm")
        self.assertEqual(self.shell.card_keys(), ["yes", "no"])
        self.shell.on_gesture("shake")                         # head shake = no
        self.assertEqual(self.nav, [])
        self.assertEqual(len(self.shell.card_keys()), 6)

    def test_break_gives_quiet_home_with_a_way_back(self):
        self.shell._on_card("break")
        self.assertEqual(self.shell.card_keys()[0], "_ready")
        self.shell._on_card("_ready")
        self.assertEqual(self.shell.card_keys()[0], "break")

    def test_parent_gate_needs_a_long_press(self):
        btn = self.shell._parent_btn
        QTest.mousePress(btn, Qt.LeftButton); QTest.qWait(300); QTest.mouseRelease(btn, Qt.LeftButton)
        self.assertEqual(self.nav, [])                         # a tap does nothing
        QTest.mousePress(btn, Qt.LeftButton); QTest.qWait(1800); QTest.mouseRelease(btn, Qt.LeftButton)
        self.assertEqual(self.nav, ["parent_hub"])

    def test_layout_fits_small_and_large_screens(self):
        for w, h in ((800, 480), (1024, 600), (1280, 800), (1920, 1080)):
            self.shell.resize(w, h)
            self.shell.show(); app.processEvents()
            self.assertGreaterEqual(self.shell._face.height(), 150, (w, h))
            for b in self.shell._cards:
                self.assertGreaterEqual(b.width(), 100, (w, h))
            self.assertFalse(self.shell.grab().isNull())
        self.shell.hide()


class GamesScreenTests(unittest.TestCase):
    def setUp(self):
        _reset_robot()
        from ui.games import GamesScreen
        self.cid = make_child("ar")
        self.screen = GamesScreen(self.cid)
        self.screen.resize(1280, 800)
        self.screen.show()
        self.said = []
        self.screen.set_speaker(lambda t, e="calm": self.said.append(t))

    def tearDown(self):
        self.screen.hide()

    def _play(self, cls, wrong_first=False):
        from games.engine import MemoryGame
        s = self.screen
        s._show_intro(cls)
        self.assertEqual(s.current_stage(), "intro")
        s._start_game()
        self.assertEqual(s.current_stage(), "play")
        view, game = s._view, s._game
        view.begin()
        if isinstance(game, MemoryGame):
            for emoji in dict.fromkeys(game.cards):
                i, j = [k for k, e in enumerate(game.cards) if e == emoji]
                view._tap(i); view._tap(j)
            view.finished.emit()
            return game
        while game.current is not None:
            buttons = {c.id: b for c, b in zip(game.current.choices, view._buttons)}
            if wrong_first:
                wid = next(c.id for c in game.current.choices if c.id != game.current.answer)
                view._tap(wid, buttons[wid])
                self.assertFalse(buttons[wid].isEnabled())     # miss put aside, same round
            view._tap(game.current.answer, buttons[game.current.answer])
            view._tap(game.current.answer, buttons[game.current.answer])   # double tap
            view._next()
        return game

    def test_all_eight_games_run_intro_to_finish(self):
        from games.engine import GAMES
        self.assertEqual(len(GAMES), 8)
        for cls in GAMES:
            game = self._play(cls)
            self.assertTrue(game.finished, cls.key)
            self.assertEqual(game.score, game.total, cls.key)
            self.assertEqual(self.screen.current_stage(), "done", cls.key)
            self.assertTrue(self.screen._auto_home.isActive())  # will return to the face
            self.screen._show_lobby(announce=False)
            self.assertEqual(self.screen.current_stage(), "lobby")

    def test_wrong_answers_do_not_score_and_level_only_rises_after_success(self):
        import games as store
        from games.engine import Counting
        game = self._play(Counting, wrong_first=True)
        self.assertEqual(game.score, 0)
        self.assertEqual(game.stars(), 1)                       # still earns a star
        self.assertEqual(store.get_level(self.cid, "counting"), 1)
        self.screen._show_lobby(announce=False)
        self._play(Counting)
        self.assertEqual(store.get_level(self.cid, "counting"), 2)

    def test_real_timing_one_full_game_and_restart(self):
        from games.engine import ShapeMatch
        s = self.screen
        s._show_intro(ShapeMatch); s._start_game(); QTest.qWait(700)
        view, game = s._view, s._game
        for _ in range(game.total):
            btn = next(b for c, b in zip(game.current.choices, view._buttons)
                       if c.id == game.current.answer)
            QTest.mouseClick(btn, Qt.LeftButton); QTest.mouseClick(btn, Qt.LeftButton)
            QTest.qWait(1500)
        self.assertEqual(s.current_stage(), "done")
        self.assertEqual(game.score, game.total)
        s._start_game()                                         # "Again"
        self.assertEqual(s.current_stage(), "play")
        self.assertIsNot(s._game, game)

    def test_wanees_explains_and_back_returns_home(self):
        from games.engine import AnimalSounds
        out = []
        self.screen.go_back.connect(lambda: out.append(1))
        self.screen._show_intro(AnimalSounds)
        self.assertIn(AnimalSounds.how["ar"], self.said)        # spoken instruction
        self.screen._on_back()
        self.assertEqual(self.screen.current_stage(), "lobby")
        self.screen._on_back()
        self.assertEqual(out, [1])


class OtherScreenTests(unittest.TestCase):
    def setUp(self):
        _reset_robot()
        self.cid = make_child("en")

    def test_provider_screen_shows_saved_keys_and_never_erases_one(self):
        import tempfile, os
        from core import secrets
        from pathlib import Path
        real = secrets.ENV_PATH
        secrets.ENV_PATH = Path(tempfile.mkdtemp()) / ".env"
        secrets.ENV_PATH.write_text("groq_api_key=test-key-123\n", encoding="utf-8")
        try:
            from ui.provider_center import ProviderCenterScreen
            s = ProviderCenterScreen(self.cid)
            self.assertTrue(s._cfg.get("groq_api_key"))             # seen as saved
            from PySide6.QtWidgets import QLabel, QLineEdit
            chips = [w.text() for w in s.findChildren(QLabel)]
            self.assertIn("key set", chips)
            fields = s.findChildren(QLineEdit)
            self.assertTrue(all(f.text() == "" for f in fields))    # secrets never shown
            groq = next(f for f in fields if "saved" in f.placeholderText())
            groq.returnPressed.emit()                               # Enter on an empty box
            self.assertEqual(secrets.read_secrets().get("groq_api_key"), "test-key-123")
        finally:
            secrets.ENV_PATH = real

    def test_schedule_persists_and_announces(self):
        from ui.visual_schedule import VisualScheduleScreen
        SPOKEN.clear()
        s = VisualScheduleScreen(self.cid)
        items = db.get_schedule(self.cid)
        self.assertEqual(len(items), 12)                        # seeded standard routine
        s._cards[0]._check_btn.click(); QTest.qWait(500)
        self.assertTrue(db.get_schedule(self.cid)[0]["done"])
        self.assertTrue(any("Well done" in t for t in SPOKEN))
        s2 = VisualScheduleScreen(self.cid)                     # reopen: still ticked
        self.assertTrue(s2._cards[0].is_done())
        self.assertFalse(s2._cards[1].is_done())

    def test_robot_settings_save_live(self):
        from ui.robot_settings import RobotSettingsScreen
        s = RobotSettingsScreen(self.cid)
        fired = []
        s.prefs_changed.connect(lambda: fired.append(1))
        s._switches["microphone_enabled"].setChecked(False)
        s._sliders["master_volume"].setValue(25)
        s._sfx_on.setChecked(False)
        prefs = db.get_robot_prefs(self.cid)
        self.assertFalse(prefs["microphone_enabled"])
        self.assertEqual(prefs["master_volume"], 0.25)
        self.assertFalse(prefs["sfx_enabled"])
        self.assertTrue(prefs["music_enabled"])                 # independent switches
        self.assertGreaterEqual(len(fired), 3)
        db.add_child_fact(self.cid, "Loves trains")              # noted by Wanees
        s._fact_edit.setText("His sister is called Mariam"); s._add_fact()
        s._reload_facts()
        self.assertEqual(s._facts.count(), 2)
        s._facts.setCurrentRow(0); s._delete_fact()
        self.assertEqual(len(db.get_child_facts(self.cid)), 1)
        s._aac_label.setText("teddy"); s._aac_add()
        self.assertEqual(len(db.list_custom_aac_cards(self.cid)), 1)
        s._test_gesture("wiggle")                               # simulated body only
        self.assertIn("simulated", s._body_status.text())

    def test_parent_hub_status_and_quick_aac(self):
        from PySide6.QtWidgets import QWidget
        from ui.aac_overlay import QuickAAC
        from ui.parent_hub import ParentHubScreen, system_status
        labels = [r[0] for r in system_status()]
        for needed in ("Mode", "Robot body", "Audio", "Offline voice"):
            self.assertIn(needed, labels)
        self.assertIsNotNone(ParentHubScreen(self.cid, None))
        host = QWidget(); host.resize(1000, 600)
        q = QuickAAC(host); chosen = []
        q.card_chosen.connect(chosen.append)
        self.assertFalse(q.is_open())
        q.toggle(); self.assertTrue(q.is_open())
        q._choose("break")
        self.assertEqual(chosen, ["break"]); self.assertFalse(q.is_open())

    def test_calm_zone_activities_are_real_and_stoppable(self):
        from audio.audio_manager import get_audio
        from core.interaction import InteractionController
        from core.robot_state import get_state_machine
        from tests.test_core import FakeEngine
        from ui.calm_zone import CalmZoneScreen
        SPOKEN.clear()
        s = CalmZoneScreen(self.cid)
        eng = FakeEngine()
        s.set_interaction(InteractionController(self.cid, eng))
        s._on_activity("breathing")
        self.assertTrue(any("Breathe" in x for x in SPOKEN))
        s._on_activity("counting")
        self.assertTrue(s._count_timer.isActive())
        s._count_n = 9; s._count_step(); s._count_step()
        self.assertFalse(s._count_timer.isActive())            # ends at ten
        if get_audio().ensure_ready():
            s._toggle_sound("rain")
            self.assertEqual(s._sound_key, "rain")
            for _ in range(60):                                 # buffer is rendered in a thread
                if get_audio().ambient_busy():
                    break
                QTest.qWait(100)
            self.assertTrue(get_audio().ambient_busy())
            s.stop_sounds(); QTest.qWait(500)
            self.assertFalse(get_audio().ambient_busy())        # stops immediately
            db.update_robot_prefs(self.cid, music_enabled=False)
            get_audio().load_prefs(self.cid)
            s._toggle_sound("ocean"); QTest.qWait(300)
            self.assertIsNone(s._sound_key)                     # parent switched music off
            get_audio().load_prefs(None)
        s._on_help("quiet")                                     # "I need quiet"
        self.assertTrue(get_state_machine().is_quiet())
        self.assertTrue(eng.spoken[-1][2])                      # acknowledged, essential

    def test_picture_board(self):
        from ui.communication_board import CommunicationBoardScreen
        b = CommunicationBoardScreen(self.cid)
        self.assertEqual(b.card_keys(), ["yes", "no", "break", "stop"])
        b.show_category("help")
        self.assertIn("too_loud", b.card_keys())
        b._on_card("too_loud")
        self.assertEqual(b._face.expression(), "comfort")


class BootTests(unittest.TestCase):
    """Start the real main window against the test database."""

    def test_boot_to_face_navigate_and_shutdown(self):
        import os
        os.environ["WANEES_WINDOWED"] = "1"
        _reset_robot()
        from core.robot_state import RobotState, get_state_machine
        cid = make_child("ar", "Boot")
        db.update_robot_prefs(cid, microphone_enabled=False, camera_enabled=False)
        db.set_setting("active_child_id", cid)
        db.set_setting("active_parent_id", db.get_all_parents()[0]["parent_id"])
        db.set_setting("first_run", False)
        import main
        main.SplashScreen = type("NoSplash", (), {
            "__init__": lambda self: None, "show": lambda self: None,
            "finished": type("S", (), {"connect": lambda self, fn: None})()})
        win = main.WaneesMainWindow()
        win._on_splash_done()
        app.processEvents()
        self.assertEqual(type(win._current_screen).__name__, "WaneesShell")   # boots to the face
        self.assertEqual(get_state_machine().state, RobotState.IDLE)
        self.assertEqual(win._hardware.name, "simulated")
        QTest.qWait(900)                                         # greeting fires
        self.assertTrue(any("Boot" in t for t in SPOKEN))

        win._navigate("games"); app.processEvents()
        self.assertEqual(get_state_machine().activity, RobotState.PLAYING)
        self.assertTrue(win._quick_aac.isVisible())              # AAC stays reachable
        win._on_quick_card("break"); QTest.qWait(600)
        self.assertEqual(type(win._current_screen).__name__, "WaneesShell")
        self.assertTrue(get_state_machine().is_quiet())
        self.assertFalse(win._quick_aac.isVisible())

        win._navigate("calm"); app.processEvents()
        self.assertEqual(get_state_machine().activity, RobotState.COMFORT_MODE)
        for dest in ("schedule", "comms", "music", "story", "talk", "camera", "photo"):
            win._navigate(dest); app.processEvents()
            self.assertNotEqual(type(win._current_screen).__name__, "WaneesShell", dest)
        win._navigate("home"); app.processEvents()
        self.assertEqual(get_state_machine().activity, RobotState.IDLE)

        win.close(); app.processEvents()
        self.assertEqual(get_state_machine().state, RobotState.SHUTTING_DOWN)


if __name__ == "__main__":
    unittest.main()
