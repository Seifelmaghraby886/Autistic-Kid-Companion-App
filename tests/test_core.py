"""Logic tests — no window, no network, no hardware."""
import random
import unittest

import tests  # noqa: F401  (sets the throw-away database + simulated body)
from tests import make_child

import database.db_manager as db


class DatabaseTests(unittest.TestCase):
    def test_migrations_applied_and_reply_column_renamed(self):
        conn = db.get_connection()
        self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], len(db._MIGRATIONS))
        cols = [r[1] for r in conn.execute("PRAGMA table_info(chat_logs)")]
        conn.close()
        self.assertIn("wanees_reply", cols)
        self.assertNotIn("aria_reply", cols)

    def test_legacy_aria_schema_is_upgraded(self):
        import sqlite3, tempfile, os
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE chat_logs (chat_id INTEGER PRIMARY KEY, child_id INTEGER, "
                  "timestamp TEXT, user_message TEXT, aria_reply TEXT)")
        c.execute("CREATE TABLE voice_settings (child_id INTEGER PRIMARY KEY, voice_name TEXT)")
        c.execute("INSERT INTO chat_logs (child_id, user_message, aria_reply) VALUES (1,'hi','hello')")
        c.execute("INSERT INTO voice_settings VALUES (1, 'ar-EG-SalmaNeural')")
        c.commit()
        db._run_migrations(c)
        self.assertEqual(c.execute("SELECT wanees_reply FROM chat_logs").fetchone()[0], "hello")
        self.assertEqual(c.execute("SELECT voice_name FROM voice_settings").fetchone()[0], "")
        c.close()

    def test_robot_prefs_defaults_and_update(self):
        cid = make_child()
        prefs = db.get_robot_prefs(cid)
        self.assertFalse(prefs["emotion_observation"])      # opt-in only
        self.assertFalse(prefs["cloud_vision_enabled"])     # opt-in only
        db.update_robot_prefs(cid, master_volume=0.3, not_a_real_key=1)
        prefs = db.get_robot_prefs(cid)
        self.assertEqual(prefs["master_volume"], 0.3)
        self.assertNotIn("not_a_real_key", prefs)

    def test_schedule_order_done_and_delete_child(self):
        cid = make_child()
        a = db.add_schedule_item(cid, "Wake up", "🌅")
        b = db.add_schedule_item(cid, "Breakfast", "🍳")
        db.move_schedule_item(b, -1)
        self.assertEqual([i["label"] for i in db.get_schedule(cid)], ["Breakfast", "Wake up"])
        db.set_schedule_done(a, True)
        self.assertTrue([i for i in db.get_schedule(cid) if i["item_id"] == a][0]["done"])
        db.update_robot_prefs(cid, sfx_enabled=False)
        db.add_custom_aac_card(cid, "needs", "teddy")
        db.log_interaction(cid, "aac", "x")
        self.assertTrue(db.delete_child(cid))               # new tables must not block it
        self.assertEqual(db.get_schedule(cid), [])

    def test_retention_purge(self):
        cid = make_child()
        db.log_chat(cid, "old", "reply")
        conn = db.get_connection()
        conn.execute("UPDATE chat_logs SET timestamp='2000-01-01T00:00:00' WHERE child_id=?", (cid,))
        conn.commit(); conn.close()
        db.log_chat(cid, "new", "reply")
        self.assertEqual(db.purge_old_history(cid, 30), 1)
        self.assertEqual(len(db.get_chat_logs(cid)), 1)


class StateMachineTests(unittest.TestCase):
    def setUp(self):
        from core.robot_state import RobotStateMachine
        self.sm = RobotStateMachine()
        self.sm.ready()

    def test_startup_and_voice_phase_returns_to_activity(self):
        from core.robot_state import RobotState as S
        self.assertEqual(self.sm.state, S.IDLE)
        self.assertTrue(self.sm.set_activity(S.PLAYING))
        self.sm.set_voice(S.SPEAKING)
        self.assertEqual(self.sm.state, S.SPEAKING)
        self.sm.set_voice(None)
        self.assertEqual(self.sm.state, S.PLAYING)          # the game is still the game

    def test_never_listens_while_speaking(self):
        from core.robot_state import RobotState as S
        self.sm.set_voice(S.SPEAKING)
        self.assertFalse(self.sm.set_voice(S.LISTENING))
        self.assertFalse(self.sm.can_listen())

    def test_quiet_mode_blocks_normal_speech_only(self):
        from core.robot_state import RobotState as S
        self.sm.set_activity(S.QUIET_MODE)
        self.assertFalse(self.sm.can_speak())
        self.assertTrue(self.sm.can_speak(essential=True))

    def test_illegal_and_post_shutdown_transitions_refused(self):
        from core.robot_state import RobotState as S
        self.assertFalse(self.sm.set_activity(S.SPEAKING))  # not an activity
        self.sm.shutting_down()
        self.assertFalse(self.sm.set_activity(S.IDLE))
        self.assertEqual(self.sm.state, S.SHUTTING_DOWN)

    def test_error_and_recover(self):
        from core.robot_state import RobotState as S
        self.sm.fail("camera lost")
        self.assertEqual(self.sm.state, S.ERROR)
        self.sm.recover()
        self.assertEqual(self.sm.state, S.IDLE)


class HardwareTests(unittest.TestCase):
    def test_dev_mode_always_gets_the_simulator(self):
        from hardware import get_hardware
        hw = get_hardware()
        self.assertEqual(hw.name, "simulated")
        self.assertTrue(hw.move(2.0, 0.0, 99))               # clamped, simulated
        _, cmd, (lin, ang, dur) = [h for h in hw.history if h[1] == "move"][-1]
        self.assertEqual((lin, dur), (1.0, 3.0))
        self.assertTrue(hw.gesture("wiggle"))
        self.assertFalse(hw.gesture("backflip"))

    def test_pi_backend_refuses_to_move_without_configured_pins(self):
        from hardware.pi_hardware import PiHardware, load_hardware_config
        cfg = load_hardware_config()
        self.assertFalse(cfg["motion_enabled"])
        self.assertIsNone(cfg["drive"]["left_motor"]["forward_pin"])   # nothing invented
        pi = PiHardware()
        pi.connect()                                         # no gpiozero on a PC: returns False
        self.assertFalse(pi.move(0.5, 0.0, 0.2))
        self.assertFalse(pi.status().motion_enabled)
        pi.stop(); pi.shutdown()                             # always safe

    def test_platform_mode(self):
        from core import platform_info
        self.assertEqual(platform_info.mode(), "dev")
        self.assertIn("system", platform_info.summary())


class AudioTests(unittest.TestCase):
    def setUp(self):
        from audio.audio_manager import AudioManager
        self.a = AudioManager()

    def test_sfx_never_exceed_the_peak_and_have_no_clicks(self):
        from audio.audio_manager import SFX_PEAK, _SFX_NOTES, synth_sfx
        for name in _SFX_NOTES:
            pcm = synth_sfx(name)
            self.assertLessEqual(abs(pcm).max() / 32767, SFX_PEAK + 0.001, name)
            self.assertEqual(int(pcm[0][0]), 0, name)        # starts from silence
            self.assertLess(abs(int(pcm[-1][0])), 400, name)  # and ends in silence

    def test_master_caps_every_channel(self):
        self.a._prefs.update(master_volume=0.4, speech_volume=1.0, music_volume=1.0, sfx_volume=1.0)
        for level in (self.a.speech_volume(), self.a.ambient_volume(), self.a.sfx_volume()):
            self.assertLessEqual(level, 0.4 + 1e-9)

    def test_speech_ducks_music_and_blocks_sfx(self):
        before = self.a.ambient_volume()
        self.a.begin_speech()
        self.assertLess(self.a.ambient_volume(), before)
        self.assertFalse(self.a.play_sfx("tap"))
        self.a.end_speech()
        self.assertAlmostEqual(self.a.ambient_volume(), before)

    def test_independent_switches_and_quiet_mode(self):
        self.a._prefs["music_enabled"] = False
        self.assertEqual(self.a.ambient_volume(), 0.0)
        self.assertGreater(self.a.sfx_volume(), 0.0)
        self.a._prefs.update(music_enabled=True, sfx_enabled=False)
        self.assertEqual(self.a.sfx_volume(), 0.0)
        self.assertGreater(self.a.ambient_volume(), 0.0)
        self.a.set_quiet(True)
        self.assertEqual((self.a.ambient_volume(), self.a.sfx_volume()), (0.0, 0.0))
        self.assertGreater(self.a.speech_volume(), 0.0)      # the AAC voice still works

    def test_playback_on_the_mixer(self):
        if not self.a.ensure_ready():
            self.skipTest("no audio device")
        self.assertTrue(self.a.play_sfx("correct"))
        self.a.stop_all()


class SoundGardenTests(unittest.TestCase):
    def test_a_stopped_or_replaced_sound_never_starts(self):
        import time as _t
        from unittest import mock
        import numpy as np
        from audio import sound_garden as sg
        from audio.audio_manager import get_audio
        mgr = get_audio()
        if not mgr.ensure_ready():
            self.skipTest("no audio device")

        def render(value, delay):
            def gen(*_a):
                _t.sleep(delay)
                return np.full((sg.SAMPLE_RATE * 10, 2), value, np.int16)
            return ("", "", gen)
        played = []

        def spy(sound, **_k):
            import pygame
            played.append(int(pygame.sndarray.array(sound)[sg.SAMPLE_RATE * 5][0]))
            return True
        with mock.patch.dict(sg.GENERATORS, {"slow": render(5, 0.5), "fast": render(9, 0)}), \
                mock.patch.object(mgr, "ambient_allowed", return_value=True), \
                mock.patch.object(mgr, "play_ambient", spy):
            sg.play_sound("slow")
            sg.stop_sound()
            _t.sleep(1.0)
            self.assertEqual(played, [])
            sg.play_sound("slow")
            sg.play_sound("fast")
            _t.sleep(1.0)
            self.assertEqual(played, [9])


class PhraseCacheTests(unittest.TestCase):
    def test_roundtrip_and_keying(self):
        import os, tempfile
        from speech import phrase_cache as pc
        pc.CACHE_DIR = __import__("pathlib").Path(tempfile.mkdtemp())
        src = os.path.join(tempfile.mkdtemp(), "a.mp3")
        open(src, "wb").write(b"ID3fake")
        self.assertIsNone(pc.get("أهلاً", "ar-EG-ShakirNeural", "-15%"))
        self.assertTrue(pc.put(src, "أهلاً", "ar-EG-ShakirNeural", "-15%"))
        self.assertIsNotNone(pc.get("أهلاً", "ar-EG-ShakirNeural", "-15%"))
        self.assertIsNone(pc.get("أهلاً", "ar-EG-SalmaNeural", "-15%"))   # other voice
        self.assertFalse(pc.put(src, "x" * 500, "v", "r"))                 # long one-offs skipped
        self.assertEqual(pc.stats()["phrases"], 1)


class AACTests(unittest.TestCase):
    def test_vocabulary_is_complete_in_both_languages(self):
        from aac import vocabulary as v
        for card in v.CARDS.values():
            for lang in ("en", "ar"):
                self.assertTrue(card.label.get(lang), card.key)
                self.assertTrue(card.reply.get(lang), card.key)
            for f in card.followups:
                self.assertIn(f, v.CARDS, card.key)
            self.assertLessEqual(len(card.followups), 3)
        for key in ("no", "stop", "break", "help_me", "too_loud", "hurt", "dont_like", "leave_me"):
            self.assertTrue(v.CARDS[key].protected, key)      # refusal/discomfort always available

    def test_interpreter_examples_from_the_brief(self):
        from aac.interpreter import AACInterpreter
        it = AACInterpreter("ar")
        play = it.interpret("games")
        self.assertEqual(play.action, "navigate:games")
        self.assertEqual(play.expression, "excited")
        sad = it.interpret("sad")
        self.assertEqual(sad.expression, "comfort")
        self.assertEqual(sad.followups, ["talk", "music", "break"])    # choices, not forced
        self.assertEqual(sad.action, "")
        self.assertIn("زعلان", sad.reply)

    def test_yes_no_only_act_on_a_pending_offer(self):
        from aac.interpreter import AACInterpreter
        it = AACInterpreter("en")
        self.assertEqual(it.interpret("yes").action, "")
        self.assertTrue(it.make_offer("calm"))
        self.assertEqual(it.interpret("no").action, "")       # refusal is respected
        self.assertEqual(it.pending_offer, "")
        it.make_offer("calm")
        self.assertEqual(it.interpret("yes").action, "navigate:calm")

    def test_board_customisation_and_protection(self):
        from aac import store
        cid = make_child()
        self.assertTrue(store.set_hidden(cid, "hug", True))
        self.assertFalse(store.set_hidden(cid, "toilet", True))        # protected
        db.add_custom_aac_card(cid, "needs", "teddy", "🧸", "I want my teddy")
        keys = [c["key"] for c in store.board(cid, "needs", "en")]
        self.assertNotIn("hug", keys)
        self.assertIn("toilet", keys)
        self.assertTrue(keys[-1].startswith("custom:"))
        for page in store.pages(store.board(cid, "help", "en"), 4):
            self.assertLessEqual(len(page), 4)


class FakeEngine:
    """Stands in for ConversationEngine: records speech, runs `then` at once."""
    def __init__(self):
        self.spoken, self.notes, self.listened, self._last_reply = [], [], 0, ""
    def say(self, text, expression="calm", style="soft", essential=False, then=None, reason=""):
        self.spoken.append((text, expression, essential)); self._last_reply = text
        if then: then()
    def note_exchange(self, said, reply): self.notes.append((said, reply))
    def listen_now(self): self.listened += 1


class InteractionTests(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        from core.interaction import InteractionController
        from core.robot_state import get_state_machine
        from audio.audio_manager import get_audio
        get_state_machine().ready(); get_audio().set_quiet(False)
        from core.robot_state import RobotState
        get_state_machine().set_activity(RobotState.IDLE)
        self.cid = make_child("ar")
        self.eng = FakeEngine()
        self.ia = InteractionController(self.cid, self.eng)
        self.nav, self.alerts, self.follow = [], [], []
        self.ia.navigate_requested.connect(self.nav.append)
        self.ia.parent_needed.connect(self.alerts.append)
        self.ia.followups_changed.connect(self.follow.append)

    def test_play_card_speaks_then_opens_games_and_is_logged(self):
        self.ia.select("games")
        self.assertEqual(self.nav, ["games"])
        self.assertEqual(self.eng.spoken[0][1], "excited")
        self.assertEqual(db.get_interactions(self.cid)[0]["kind"], "aac")
        self.assertEqual(len(self.eng.notes), 1)              # reaches conversation memory

    def test_sad_card_offers_choices_and_logs_the_feeling(self):
        self.ia.select("sad")
        self.assertEqual(self.nav, [])
        self.assertEqual([c["key"] for c in self.follow[-1]], ["talk", "music", "break"])
        self.assertEqual(db.get_emotion_logs(self.cid)[0]["source"], "aac")

    def test_break_enters_quiet_mode_and_offers_stop_being_made(self):
        from core.robot_state import get_state_machine
        from audio.audio_manager import get_audio
        self.ia.select("break")
        self.assertTrue(get_state_machine().is_quiet())
        self.assertTrue(get_audio().is_quiet())
        self.assertTrue(self.eng.spoken[-1][2])               # reply is essential speech
        self.assertFalse(self.ia.offer("games"))              # no questions during quiet
        self.ia.select("games")                               # the child re-engages
        self.assertFalse(get_state_machine().is_quiet())

    def test_help_alerts_the_parent(self):
        self.ia.select("help_me")
        self.assertEqual(len(self.alerts), 1)
        kinds = [r["kind"] for r in db.get_interactions(self.cid)]
        self.assertIn("parent_alert", kinds)

    def test_stop_halts_the_body(self):
        from hardware import get_hardware
        hw = get_hardware(); n = len(hw.history)
        self.ia.select("stop")
        self.assertEqual(hw.history[-1][1], "stop")
        self.assertGreater(len(hw.history), n)

    def test_offer_yes_navigates_no_does_not(self):
        self.assertTrue(self.ia.offer("calm"))
        self.ia.select("no")
        self.assertEqual(self.nav, [])
        self.ia.offer("calm"); self.ia.select("yes")
        self.assertEqual(self.nav, ["calm"])

    def test_talk_card_opens_the_microphone(self):
        self.ia.select("talk")
        self.assertEqual(self.eng.listened, 1)


class GameEngineTests(unittest.TestCase):
    def test_every_quiz_game_at_every_level_is_playable_to_the_end(self):
        from games.engine import GAMES, MemoryGame
        for cls in GAMES:
            if cls is MemoryGame:
                continue
            for level in (1, 2, 3):
                for seed in range(15):
                    g = cls(level=level, lang="ar", rng=random.Random(seed))
                    rounds = 0
                    while True:
                        r = g.next_round()
                        if r is None:
                            break
                        rounds += 1
                        ids = [c.id for c in r.choices]
                        self.assertIn(r.answer, ids, f"{cls.key} L{level}")       # solvable
                        self.assertEqual(len(ids), len(set(ids)), cls.key)        # no duplicates
                        self.assertLessEqual(len(ids), 4)
                        self.assertTrue(r.question)
                        for c in r.choices:
                            self.assertTrue(c.label, cls.key)
                        self.assertTrue(g.answer(r.answer))
                    self.assertEqual(rounds, g.total)
                    self.assertTrue(g.finished)
                    self.assertEqual(g.score, g.total)
                    self.assertEqual(g.stars(), 3)

    def test_double_tap_never_scores_twice_and_miss_is_retried(self):
        from games.engine import Counting
        g = Counting(level=3, rng=random.Random(1))
        r = g.next_round()
        wrong = next(c.id for c in r.choices if c.id != r.answer)
        self.assertFalse(g.answer(wrong))
        self.assertIsNone(g.answer(wrong))                    # same miss ignored
        self.assertTrue(g.answer(r.answer))
        self.assertIsNone(g.answer(r.answer))                 # double tap ignored
        self.assertEqual(g.score, 0)                          # not first try
        r = g.next_round()
        self.assertTrue(g.answer(r.answer)); self.assertIsNone(g.answer(r.answer))
        self.assertEqual(g.score, 1)

    def test_emotion_game_only_uses_faces_the_robot_can_show(self):
        from games.engine import EmotionMatch
        from ui.robot_face import _EXPR
        for key, *_ in EmotionMatch.ITEMS:
            self.assertIn(key, _EXPR)

    def test_routine_is_always_in_the_same_order(self):
        from games.engine import RoutineOrder
        answers = []
        for seed in range(5):
            g = RoutineOrder(level=3, rng=random.Random(seed)); seq = []
            while (r := g.next_round()):
                seq.append(r.answer); g.answer(r.answer)
            answers.append(seq)
        self.assertTrue(all(a == answers[0] for a in answers))
        self.assertEqual(answers[0][-1], "sleep")

    def test_opposites_never_offers_the_shown_item(self):
        from games.engine import Opposites
        for seed in range(30):
            g = Opposites(level=3, rng=random.Random(seed))
            while (r := g.next_round()):
                self.assertNotIn(r.target_text, [c.label for c in r.choices])
                g.answer(r.answer)

    def test_memory_game(self):
        from games.engine import MemoryGame
        g = MemoryGame(level=1, rng=random.Random(3))
        self.assertEqual(len(g.cards), 6)
        a = 0; b = next(i for i in range(1, 6) if g.cards[i] != g.cards[0])
        self.assertEqual(g.flip(a), "first"); self.assertEqual(g.flip(a), "ignored")
        self.assertEqual(g.flip(b), "miss")
        self.assertEqual(g.flip(2), "ignored")                # locked until hidden
        g.hide_miss()
        for emoji in set(g.cards):
            i, j = [k for k, e in enumerate(g.cards) if e == emoji]
            self.assertEqual(g.flip(i), "first"); self.assertEqual(g.flip(j), "match")
        self.assertTrue(g.finished); self.assertEqual(g.score, 3)

    def test_level_progression_is_gradual_and_stored_per_child(self):
        import games as store
        from games.engine import next_level
        self.assertEqual(next_level(1, 5, 5), 2)
        self.assertEqual(next_level(3, 5, 5), 3)
        self.assertEqual(next_level(2, 3, 5), 2)
        self.assertEqual(next_level(2, 1, 5), 1)
        cid = make_child()
        self.assertEqual(store.get_level(cid, "counting"), 1)
        self.assertEqual(store.record_result(cid, "counting", 1, 4, 4), 2)
        self.assertEqual(store.get_level(cid, "counting"), 2)
        self.assertEqual(store.get_level(cid, "memory"), 1)


class LanguageAndSafetyTests(unittest.TestCase):
    def test_wake_word_and_navigation(self):
        from core.intent_router import route
        self.assertEqual(route("Wanees open games"), ("navigate", "games"))
        self.assertEqual(route("يا ونيس افتح الألعاب؟"), ("navigate", "games"))
        self.assertEqual(route("I like to play with my dog")[0], "talk")
        self.assertEqual(route("stop"), ("command", "stop"))
        self.assertEqual(route("Wani's, open the calm zone please")[1], "calm")   # STT spelling

    def test_a_refusal_never_opens_the_thing_refused(self):
        from core.intent_router import route
        for text in ("أنا زعلان النهارده ومش عايز أتكلم", "مش عايز ألعب",
                     "I don't want to play games", "Wanees I do not want music", "لا مش عايز الألعاب"):
            self.assertEqual(route(text)[0], "talk", text)

    def test_local_companion_answers_in_egyptian_arabic(self):
        from ai.local_companion import reply
        child = {"name": "Mazy", "language": "ar"}
        self.assertIn("ونيس", reply("انت مين؟", child)["reply"])
        self.assertEqual(reply("أنا زعلان", child)["face_expression"], "comfort")
        r = reply("حاجة مش معروفة خالص", child)
        self.assertTrue(r["reply"]); self.assertTrue(r["reason"].startswith("local"))
        for msa in ("ماذا", "أريد", "الآن", "لماذا"):
            for text in ("أهلا", "أنا زعلان", "عايز ألعب", "جعان", "شكرا", "بلا"):
                self.assertNotIn(msa, reply(text, child)["reply"])

    def test_safety_filter_catches_arabic(self):
        from ai.safety_filter import InputSafetyFilter as F
        self.assertTrue(F.is_blocked("أنا عايز أموت"))
        self.assertTrue(F.is_blocked("بابا بيضربني"))
        self.assertTrue(F.is_blocked("I want to die"))
        self.assertFalse(F.is_blocked("عايز ألعب"))

    def test_cloud_ai_switch_keeps_everything_local(self):
        cid = make_child("ar", "Nour")
        db.update_robot_prefs(cid, cloud_ai_enabled=False)
        from ai import multi_provider as mp
        called = []
        original = mp._load_config
        mp._load_config = lambda: called.append(1) or {}
        try:
            resp = mp.get_wanees_response("أهلا", cid)
        finally:
            mp._load_config = original
        self.assertEqual(called, [])                          # no provider was even configured
        self.assertTrue(resp["reason"].startswith("local"))

    def test_cloud_vision_is_blocked_unless_enabled(self):
        import numpy as np
        from vision.vlm_emotion import analyze_frame
        cid = make_child()
        db.set_setting("active_child_id", cid)
        out = analyze_frame(np.zeros((48, 48, 3), dtype=np.uint8), {"name": "X", "age": 7})
        self.assertIn("off", out.get("error", ""))

    def test_default_voice_is_egyptian_male_and_configurable(self):
        from speech import tts_engine as t
        self.assertEqual(t.VOICE_MAP_MALE["ar"], "ar-EG-ShakirNeural")
        self.assertTrue(t.default_voice("ar").startswith("ar-EG-"))


class LastingMemoryTests(unittest.TestCase):
    """Facts Wanees keeps about a child across restarts."""

    def _fake_cloud(self, mp, reply):
        """Route the provider chain to a canned reply; returns an undo function."""
        saved = (mp._load_config, mp._call_groq)
        seen = {}

        def fake_groq(user_msg, system_prompt, cfg, lang, chat_history=None):
            seen["prompt"] = system_prompt
            return dict(reply)
        fake_groq.__name__ = "_call_groq"
        mp._load_config = lambda: {"ai_provider": "groq"}
        mp._call_groq = fake_groq
        mp.reset_provider_breakers()

        def undo():
            mp._load_config, mp._call_groq = saved
        return seen, undo

    REPLY = {"reply": "لولو اسم حلو!", "face_expression": "happy", "tts_style": "soft",
             "suggested_activity": "none", "comfort_mode": False, "parent_alert": False,
             "memory_update": "", "remember": "قطة يوسف اسمها لولو", "reason": "ok"}

    def test_facts_are_deduplicated_capped_and_deletable(self):
        cid = make_child("ar", "Facts")
        a = db.add_child_fact(cid, "قطة يوسف اسمها لولو")
        self.assertEqual(db.add_child_fact(cid, "قطة يوسف إسمها لولو."), a)   # same fact
        self.assertIsNone(db.add_child_fact(cid, "  "))
        mine = db.add_child_fact(cid, "His sister is called Mariam", source="parent")
        for i in range(db.MAX_CHILD_FACTS + 5):
            db.add_child_fact(cid, f"likes toy{i}")
        self.assertNotEqual(db.add_child_fact(cid, "likes cats"), db.add_child_fact(cid, "likes cars"))
        facts = db.get_child_facts(cid)
        self.assertEqual(len(facts), db.MAX_CHILD_FACTS)
        self.assertIn(mine, [f["fact_id"] for f in facts])      # a parent's note is never dropped
        db.delete_child_fact(mine)
        self.assertNotIn(mine, [f["fact_id"] for f in db.get_child_facts(cid)])
        self.assertTrue(db.delete_child(cid))                   # table is covered by deletion

    def test_a_fact_from_a_reply_is_kept_and_reaches_the_next_prompt(self):
        from ai import multi_provider as mp
        cid = make_child("ar", "يوسف")
        hist = [{"role": "user", "content": "x"}, {"role": "assistant", "content": "y"}]
        seen, undo = self._fake_cloud(mp, self.REPLY)
        try:
            r = mp.get_wanees_response("عندي قطة اسمها لولو", cid, chat_history=hist)
            self.assertEqual(r["remember"], "")                 # internal: not handed on
            self.assertEqual([f["fact"] for f in db.get_child_facts(cid)], ["قطة يوسف اسمها لولو"])
            mp.get_wanees_response("أهلا تاني", cid, chat_history=hist)
            self.assertIn("قطة يوسف اسمها لولو", seen["prompt"])
            self.assertEqual(len(db.get_child_facts(cid)), 1)   # repeated, not duplicated
        finally:
            undo()

    def test_every_stored_fact_and_the_last_topic_reach_the_prompt(self):
        from ai.prompt_builder import build_system_prompt
        cid = make_child("en", "Full")
        db.add_child_fact(cid, "His sister is called Mariam", source="parent")
        for i in range(db.MAX_CHILD_FACTS - 1):
            db.add_child_fact(cid, f"likes toy{i}")
        db.update_ai_memory(cid, last_topic="talked about the swimming race")
        p = build_system_prompt(db.get_child(cid), db.get_child_preferences(cid),
                                db.get_ai_memory(cid), "calm", "home", "none")
        facts = db.get_child_facts(cid)
        self.assertEqual(len(facts), db.MAX_CHILD_FACTS)
        for f in facts:
            self.assertIn(f["fact"] + "\n", p)
        self.assertIn("talked about the swimming race", p)

    def test_nothing_is_kept_when_memory_is_off_or_on_a_parent_alert(self):
        from ai import multi_provider as mp
        hist = [{"role": "user", "content": "x"}, {"role": "assistant", "content": "y"}]
        cid = make_child("ar", "Private")
        db.update_robot_prefs(cid, remember_conversations=False)
        seen, undo = self._fake_cloud(mp, self.REPLY)
        try:
            mp.get_wanees_response("عندي قطة اسمها لولو", cid, chat_history=hist)
        finally:
            undo()
        self.assertEqual(db.get_child_facts(cid), [])
        cid2 = make_child("ar", "Alert")
        seen, undo = self._fake_cloud(mp, dict(self.REPLY, parent_alert=True))
        try:
            mp.get_wanees_response("حاجة وحشة حصلت", cid2, chat_history=hist)
        finally:
            undo()
        self.assertEqual(db.get_child_facts(cid2), [])

    def test_parser_reads_the_remember_field(self):
        from ai.response_parser import parse_wanees_response as parse
        self.assertEqual(parse('{"reply":"hi","remember":"Adam loves trains"}')["remember"],
                         "Adam loves trains")
        self.assertEqual(parse('{"reply":"hi","remember":"none"}')["remember"], "")
        self.assertEqual(parse('{"reply":"hi"}')["remember"], "")
        self.assertEqual(parse('{"reply":"hi","remember":["a fact"]}')["remember"], "a fact")


class VoiceMoodTests(unittest.TestCase):
    """Mood in the voice: speed/pitch on the free voice, acted takes from disk."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        from speech import phrase_cache, tts_engine as t
        self.t, self.pc = t, phrase_cache
        self._saved = (phrase_cache.CACHE_DIR, t._load_tts_config, t._play_with_pygame,
                       t._generate_edge_tts_mp3, t._generate_elevenlabs_mp3, t._do_speak)
        phrase_cache.CACHE_DIR = Path(tempfile.mkdtemp())
        # ElevenLabs is a restricted provider (terms: no under-18 users); these
        # tests cover its code path with the developer override switched on.
        self.cfg = {"elevenlabs_api_key": "k", "elevenlabs_voice_id": "V1",
                    "dev_allow_restricted_providers": True}
        t._load_tts_config = lambda: dict(self.cfg)
        self.played, self.made, self.eleven = [], [], []
        t._play_with_pygame = lambda path: self.played.append(path)
        t._eleven_rest_until = 0.0

        def edge(text, voice, rate, pitch="+0Hz"):
            self.made.append((text, voice, rate, pitch))
            f = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            f.write(b"x" * 64); f.close()
            return f.name

        def eleven(text, key, cfg, stability=0.55):
            self.eleven.append((text, cfg.get("elevenlabs_model"), cfg.get("elevenlabs_voice_id")))
            f = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            f.write(b"y" * 64); f.close()
            return f.name
        t._generate_edge_tts_mp3, t._generate_elevenlabs_mp3 = edge, eleven

    def tearDown(self):
        t = self.t
        (self.pc.CACHE_DIR, t._load_tts_config, t._play_with_pygame,
         t._generate_edge_tts_mp3, t._generate_elevenlabs_mp3, t._do_speak) = self._saved

    def test_expression_maps_to_a_mood(self):
        t = self.t
        self.assertEqual(t.mood_for("excited"), "excited")
        self.assertEqual(t.mood_for("happy"), "happy")
        self.assertEqual(t.mood_for("sad"), "sad")
        self.assertEqual(t.mood_for("surprised"), "surprised")
        self.assertEqual(t.mood_for("whatever"), "calm")
        self.assertEqual(t._shift_rate("-15%", 12), "-3%")
        self.assertEqual(t._shift_rate("+0%", -5), "-5%")

    def test_mood_changes_speed_and_pitch_and_parents_can_switch_it_off(self):
        t = self.t
        calls = []
        t._do_speak = lambda *a: calls.append(a)
        cid = make_child("en", "Moody")
        tests.REAL_SPEAK("Well done", cid, blocking=True, essential=True, mood="excited")
        tests.REAL_SPEAK("Well done", cid, blocking=True, essential=True)                       # no mood given
        tests.REAL_SPEAK("Well done", cid, style="very_slow", blocking=True, essential=True, mood="excited")
        db.update_robot_prefs(cid, expressive_voice=False)
        tests.REAL_SPEAK("Well done", cid, blocking=True, essential=True, mood="excited")
        rate_pitch = [(c[2], c[3], c[5]) for c in calls]
        self.assertEqual(rate_pitch[0], ("-3%", "+16Hz", True))
        self.assertEqual(rate_pitch[1], ("-15%", "+0Hz", True))
        self.assertEqual(rate_pitch[2], ("-30%", "+0Hz", False))        # slow speech stays even
        self.assertEqual(rate_pitch[3], ("-15%", "+0Hz", False))        # lively voice off

    def test_live_speech_uses_the_fast_elevenlabs_model(self):
        t = self.t
        t._do_speak("hello there", "en-US-AndrewNeural", "-9%", "+8Hz", "happy", True)
        self.assertEqual(self.eleven, [("hello there", "eleven_flash_v2_5", "V1")])
        self.assertEqual(self.made, [])
        t._do_speak("hello there", "en-US-AndrewNeural", "-9%", "+8Hz", "happy", True)
        self.assertEqual(len(self.eleven), 1)                           # second time: from disk

    def test_live_acting_switch_uses_v3_and_tags_are_never_read_by_the_free_voice(self):
        t = self.t
        t._do_speak("You came", "en-US-AndrewNeural", "-9%", "+12Hz", "surprised", True,
                    "[gasps] You came")
        self.assertEqual(self.eleven, [("You came", "eleven_flash_v2_5", "V1")])   # fast: no tag
        self.cfg["live_acting"] = True
        t._do_speak("You came back", "en-US-AndrewNeural", "-9%", "+12Hz", "surprised", True,
                    "[gasps] You came back")
        self.assertEqual(self.eleven[-1], ("[gasps] You came back", "eleven_v3", "V1"))
        self.cfg["tts_preferred"] = "edge"
        t._do_speak("You came back again", "en-US-AndrewNeural", "-9%", "+12Hz", "surprised", True,
                    "[gasps] You came back again")
        self.assertEqual(self.made[0][0], "You came back again")

    def test_lively_voice_off_uses_the_plain_model(self):
        t = self.t
        t._do_speak("hello there", "en-US-AndrewNeural", "-15%", "+0Hz", None, False)
        self.assertEqual(self.eleven, [("hello there", "eleven_flash_v2_5", "V1")])

    def test_edge_preference_keeps_live_speech_on_the_free_voice(self):
        self.cfg["tts_preferred"] = "edge"
        t = self.t
        t._do_speak("hello there", "en-US-AndrewNeural", "-9%", "+8Hz", "happy", True)
        self.assertEqual(self.eleven, [])
        self.assertEqual(self.made, [("hello there", "en-US-AndrewNeural", "-9%", "+8Hz")])

    def test_quota_error_rests_elevenlabs_and_the_free_voice_answers(self):
        t = self.t

        def out_of_quota(text, key, cfg, stability=0.55):
            self.eleven.append(text)
            raise RuntimeError("ElevenLabs HTTP 402: quota exceeded")
        t._generate_elevenlabs_mp3 = out_of_quota
        t._do_speak("first line", "en-US-AndrewNeural", "-9%")
        t._do_speak("second line", "en-US-AndrewNeural", "-9%")
        self.assertEqual(self.eleven, ["first line"])                   # not retried
        self.assertEqual([m[0] for m in self.made], ["first line", "second line"])

    def test_a_plain_cached_phrase_is_used_rather_than_waiting(self):
        self.cfg["tts_preferred"] = "edge"
        t = self.t
        t._do_speak("offline line", "ar-EG-ShakirNeural", "-15%")      # the pre-generated set
        self.assertEqual(len(self.made), 1)
        t._do_speak("offline line", "ar-EG-ShakirNeural", "-9%", "+8Hz", "happy", True)
        self.assertEqual(len(self.made), 1)
        self.assertEqual(len(self.played), 2)

    def test_acted_take_is_recorded_once_and_then_plays_without_a_key(self):
        t = self.t
        self.assertEqual(t.cache_expressive("Amazing! You did it!", "excited"), "cached")
        self.assertEqual(self.eleven, [("[excited] Amazing! You did it!", "eleven_v3", "V1")])
        self.assertEqual(t.cache_expressive("Amazing! You did it!", "excited"), "exists")
        self.cfg["elevenlabs_api_key"] = ""                              # key gone, offline
        t._do_speak("Amazing! You did it!", "en-US-AndrewNeural", "-3%", "+16Hz", "excited", True)
        self.assertEqual(len(self.played), 1)
        self.assertEqual(self.made, [])                                  # the take, not a new synthesis
        t._do_speak("Amazing! You did it!", "en-US-AndrewNeural", "-30%", "+0Hz", None, False)
        self.assertEqual(len(self.made), 1)                              # parent's even voice wins
        self.cfg["elevenlabs_voice_id"] = "V2"                           # another voice: no stale take
        t._do_speak("Amazing! You did it!", "en-US-AndrewNeural", "-3%", "+16Hz", "excited", True)
        self.assertEqual(len(self.made), 2)


class VoiceEmotionTests(unittest.TestCase):
    """Emotion tags reach the voice but never the screen."""

    def test_tags_are_stripped_but_arabic_brackets_are_kept(self):
        from core.audio_tags import strip_audio_tags
        self.assertEqual(strip_audio_tags("[gasps] Wow! [laughs] So fun."), "Wow! So fun.")
        self.assertEqual(strip_audio_tags("[excited] أهلاً [يا بطل]"), "أهلاً [يا بطل]")

    def test_excited_face_is_accepted(self):
        from ai.response_parser import parse_wanees_response
        self.assertEqual(parse_wanees_response('{"reply":"hi","face_expression":"excited"}')
                         ["face_expression"], "excited")

    def test_prompt_offers_tags_only_when_the_lively_voice_is_on(self):
        from ai.prompt_builder import build_system_prompt
        cid = make_child("en", "Tala")
        args = lambda: (db.get_child(cid), db.get_child_preferences(cid), db.get_ai_memory(cid),
                        "calm", "home", "none")
        self.assertIn("[gasps]", build_system_prompt(*args()))
        db.update_robot_prefs(cid, expressive_voice=False)
        self.assertNotIn("[gasps]", build_system_prompt(*args()))


class CompanionTests(unittest.TestCase):
    """Reminders before an appointment, the follow-up after, daily check-ins."""

    def setUp(self):
        from datetime import datetime
        self.cid = make_child("en", "Rami")
        db.update_robot_prefs(self.cid, checkins_enabled=False)
        self.day = "2030-03-04"
        self.at = lambda hm: datetime.fromisoformat(f"{self.day}T{hm}")

    def kinds(self, hm):
        from core.companion import due_actions
        return [a["kind"] for a in due_actions(self.cid, self.at(hm))]

    def test_reminds_once_before_and_asks_once_after(self):
        from core.companion import due_actions, mark_delivered
        rid = db.add_reminder(self.cid, "the dentist", f"{self.day}T18:00",
                              remind_before_min=30, ask_after_min=60)
        self.assertEqual(self.kinds("17:00"), [])
        actions = due_actions(self.cid, self.at("17:30"))
        self.assertEqual([a["kind"] for a in actions], ["reminder"])
        self.assertIn("6 o'clock", actions[0]["text"])
        mark_delivered(self.cid, actions[0], self.at("17:30"))
        self.assertEqual(self.kinds("17:50"), [])
        follow = due_actions(self.cid, self.at("19:05"))
        self.assertEqual([a["kind"] for a in follow], ["followup"])
        mark_delivered(self.cid, follow[0], self.at("19:05"))("It was okay")
        self.assertEqual(db.get_reminder(rid)["outcome"], "It was okay")
        self.assertEqual(self.kinds("19:30"), [])

    def test_morning_checkin_mentions_todays_appointment_once(self):
        from core.companion import due_actions, mark_delivered
        db.update_robot_prefs(self.cid, checkins_enabled=True, morning_checkin="08:00")
        db.add_reminder(self.cid, "swimming", f"{self.day}T16:00")
        actions = due_actions(self.cid, self.at("08:30"))
        self.assertEqual(actions[0]["kind"], "checkin")
        self.assertIn("swimming at 4 o'clock", actions[0]["text"])
        mark_delivered(self.cid, actions[0], self.at("08:30"))("School then swimming")
        self.assertNotIn("checkin", self.kinds("09:00"))
        self.assertEqual(db.get_checkins(self.cid, self.day)[0]["answer"], "School then swimming")

    def test_weekly_reminder_moves_to_next_week(self):
        from core.companion import roll_repeating
        rid = db.add_reminder(self.cid, "speech therapy", f"{self.day}T10:00", repeat="weekly")
        roll_repeating(self.cid, self.at("23:00"))
        self.assertEqual(db.get_reminder(rid)["due_at"], "2030-03-11T10:00")

    def test_parent_answers_reach_the_prompt(self):
        from ai.prompt_builder import build_system_prompt
        db.set_child_details(self.cid, {"pets": "a dog called Max", "avoid": "the hospital"})
        p = build_system_prompt(db.get_child(self.cid), db.get_child_preferences(self.cid),
                                db.get_ai_memory(self.cid), "calm", "home", "none")
        self.assertIn("a dog called Max", p)
        self.assertIn("NEVER mention or say: the hospital", p)

    def test_summary_without_ai_still_reports_the_day(self):
        from core import daily_summary
        from datetime import date
        db.update_robot_prefs(self.cid, cloud_ai_enabled=False)
        db.log_chat(self.cid, "I drew a train", "That sounds nice.")
        text = daily_summary.write_summary(self.cid, date.today().isoformat())
        self.assertIn("I drew a train", text)
        self.assertEqual(db.get_daily_summary(self.cid, date.today().isoformat())["source"], "plain")


class ListeningTests(unittest.TestCase):
    """Speech-to-text helpers: sensitivity, name hints, transcript cleanup."""

    def test_voice_model_tells_speech_from_noise(self):
        import numpy as np
        from speech.stt_engine import speech_probability
        rng = np.random.default_rng(1)
        noise = (rng.normal(0, 300, 8192)).astype(np.int16).tobytes()
        p = speech_probability(noise)
        if p is None:
            self.skipTest("voice model not installed")
        self.assertLess(p, 0.5)

    def test_soft_voice_counts_as_speech(self):
        from speech.stt_engine import speech_threshold, keep_threshold
        self.assertLessEqual(speech_threshold(30), 120)        # quiet room: very sensitive
        self.assertLessEqual(speech_threshold(1000), 550)      # noisy room: capped
        self.assertLess(keep_threshold(speech_threshold(30)), speech_threshold(30))

    def test_name_hints_come_from_the_parent(self):
        from speech.stt_engine import keyterms_for
        cid = make_child(name="Seif")
        db.set_child_details(cid, {"pets": "a cat called Lulu",
                                   "siblings": "Lina (4), Omar (10)",
                                   "teacher": "مس سارة", "fav_show": "Bluey"})
        terms = keyterms_for(cid)
        for t in ("ونيس", "Seif", "Lulu", "Lina", "Omar", "مس سارة", "Bluey"):
            self.assertIn(t, terms)
        self.assertTrue(all(len(t) <= 50 for t in terms))
        self.assertLessEqual(len(terms), 50)

    def test_scribe_request_sends_each_name_as_its_own_field(self):
        from speech import stt_engine
        w = stt_engine.STTWorker.__new__(stt_engine.STTWorker)
        w._lang, w._child_id = "ar-EG", make_child(name="Mariam")
        fields = w._scribe_fields({})
        self.assertIn(("model_id", "scribe_v1"), fields)
        self.assertIn(("tag_audio_events", "false"), fields)
        self.assertIn(("language_code", "ara"), fields)
        self.assertIn(("keyterms", "Mariam"), fields)
        self.assertIn(("model_id", "scribe_v2"),
                      w._scribe_fields({"elevenlabs_stt_model": "scribe_v2"}))
        self.assertNotIn("keyterms", [k for k, _ in w._scribe_fields({"stt_name_hints": False})])

    def test_transcript_cleanup(self):
        from speech.stt_engine import clean_transcript
        self.assertEqual(clean_transcript("(ضحك) أنا عايز ألعب"), "أنا عايز ألعب")
        self.assertEqual(clean_transcript("[music]"), "")
        self.assertEqual(clean_transcript("ترجمة نانسي قنقر"), "")
        self.assertEqual(clean_transcript("Thanks for watching!"), "")
        self.assertEqual(clean_transcript("نهايه الدرس"), "")
        self.assertEqual(clean_transcript("زهقت في نهاية الدرس"), "زهقت في نهاية الدرس")

    def test_audio_is_trimmed_and_raised(self):
        import numpy as np
        from speech.stt_engine import prepare_audio
        rate = 16000
        quiet = np.zeros(rate * 3, dtype=np.float32)
        t = np.arange(rate) / rate
        quiet[rate:2 * rate] = 400 * np.sin(2 * np.pi * 300 * t)   # 1 s of soft "speech"
        out = np.frombuffer(prepare_audio(quiet.astype(np.int16).tobytes(), rate), np.int16)
        self.assertLess(len(out), len(quiet))                       # long silence trimmed
        self.assertGreater(np.abs(out).max(), 3000)                 # soft voice made louder


class EgypTalkTests(unittest.TestCase):
    def test_a_child_never_waits_for_the_model_to_load(self):
        import time as _t
        from unittest import mock
        from speech import egyptalk
        with mock.patch.object(egyptalk, "available", return_value=True), \
                mock.patch.dict(egyptalk._proc, {"p": None}), egyptalk._lock:
            t0 = _t.time()                      # the lock is held: model loading
            self.assertEqual(egyptalk.transcribe("x.wav", {}, wait=False), "")
            self.assertLess(_t.time() - t0, 0.5)


class ParentQuestionTests(unittest.TestCase):
    def test_every_favourite_is_its_own_question(self):
        from core.child_questions import QUESTION_KEYS
        for k in ("fav_game", "fav_song", "fav_food", "fav_show", "fav_toy",
                  "fav_color", "fav_animal", "mother", "father", "teacher", "bedtime"):
            self.assertIn(k, QUESTION_KEYS)
        self.assertEqual(len(QUESTION_KEYS), len(set(QUESTION_KEYS)))

    def test_old_answers_are_still_shown_and_used(self):
        from core.child_questions import QUESTION_KEYS, describe_for_prompt
        for old in ("nickname", "family", "pets", "school", "therapy", "interests",
                    "favorites", "dislikes", "sensory", "meltdown_signs", "calming",
                    "communication", "routine", "goals", "praise", "avoid", "health"):
            self.assertIn(old, QUESTION_KEYS)
        text = describe_for_prompt({"fav_song": "Baby Shark", "favorites": "bubbles"})
        self.assertIn("Favourite song: Baby Shark", text)
        self.assertIn("bubbles", text)

    def test_form_round_trip(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from ui.child_details_form import ChildDetailsForm
        f = ChildDetailsForm()
        f.set_answers({"fav_game": "hide and seek", "calming": "slow breaths\ncounting"})
        a = f.answers()
        self.assertEqual(a["fav_game"], "hide and seek")
        self.assertEqual(a["calming"], "slow breaths\ncounting")


class ThemeTests(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        from ui import theme
        theme.uninstall()

    def test_fonts_scale_and_colours_swap(self):
        from ui.theme import transform
        css = "QLabel { font-size: 14px; color: #2e9fd6; border: 1px solid rgba(46,159,214,0.2); }"
        self.assertIn("font-size: 14px", transform(css, {}, 1.0))
        self.assertIn("font-size: 16px", transform(css, {}, 1.12))
        out = transform(css, {"primary": "#2F80ED"}, 1.0)
        self.assertIn("#2F80ED", out)
        self.assertIn("rgba(47,128,237,0.2)", out)
        self.assertNotIn("#2e9fd6", out.lower())

    def test_bad_colours_are_ignored(self):
        from ui.theme import clean_theme
        self.assertEqual(clean_theme({"primary": "red", "nope": "#000000",
                                      "text": "#112233"}), {"text": "#112233"})

    def test_live_change_and_reset(self):
        from unittest import mock
        from PySide6.QtWidgets import QLabel
        from ui import theme
        with mock.patch.object(theme, "saved_settings", return_value=({}, 1.0)):
            theme.install()
        lbl = QLabel()
        lbl.setStyleSheet("font-size: 20px; color: #2E9FD6;")
        theme.apply({"primary": "#3BA776"}, 1.25)
        self.assertIn("font-size: 25px", lbl.styleSheet() and
                      QLabel.__mro__[0]._wanees_orig_get(lbl))
        self.assertIn("#3BA776", QLabel._wanees_orig_get(lbl))
        self.assertEqual(lbl.styleSheet(), "font-size: 20px; color: #2E9FD6;")  # original kept
        lbl.setStyleSheet(lbl.styleSheet() + " padding: 2px;")                  # no double scaling
        self.assertIn("font-size: 25px", QLabel._wanees_orig_get(lbl))
        theme.apply({}, 1.0)
        self.assertIn("font-size: 20px; color: #2E9FD6", QLabel._wanees_orig_get(lbl))

    def test_parent_screen_saves_and_resets(self):
        from unittest import mock
        from ui import theme
        with mock.patch.object(theme, "saved_settings", return_value=({}, 1.0)):
            theme.install()
        from ui.look_settings import LookSettings
        with mock.patch.object(theme, "save_settings", return_value=True) as save, \
                mock.patch.object(theme, "reset_settings", return_value=True) as reset:
            w = LookSettings()
            w.set_theme(theme.PRESETS["Ocean blue"])
            self.assertEqual(theme.current()[0]["primary"], "#2F80ED")
            w.set_scale(1.25)
            self.assertEqual(theme.current()[1], 1.25)
            self.assertTrue(save.called)
            w.reset()
            self.assertEqual(theme.current(), ({}, theme.DEFAULT_SCALE))
            reset.assert_called_once()


class ListenLoopTests(unittest.TestCase):
    """After Wanees speaks, the microphone must open again by itself."""

    def test_mic_reopens_after_greeting_and_after_each_reply(self):
        import time as _t
        from unittest import mock
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from core import auto_listening_engine as ale
        from core.conversation import ConversationEngine
        from core.robot_state import get_state_machine
        get_state_machine().ready()
        opened = []

        def fake_listen(self):
            opened.append(1)
            self.set_state(ale.ListenState.LISTENING)

        def pump(sec):
            end = _t.time() + sec
            while _t.time() < end:
                app.processEvents()

        with mock.patch("speech.tts_engine.speak", lambda *a, **k: _t.sleep(0.2)),                 mock.patch.object(ale.AutoListeningEngine, "listen", fake_listen):
            eng = ConversationEngine(make_child("ar"))
            eng.start()
            pump(2.5)
            self.assertTrue(opened, "mic did not open after the greeting")
            n = len(opened)
            eng._on_ai_ready({"reply": "إنت عامل إيه؟", "face_expression": "happy"}, "أهلاً")
            pump(2.5)
            self.assertGreater(len(opened), n, "mic did not open after a reply")
            eng.shutdown()


class DevLogTests(unittest.TestCase):
    def test_records_prints_steps_and_thread_errors(self):
        import threading
        from core import devlog
        devlog.install()
        before = devlog.since(0)
        last = before[-1].seq if before else 0
        print("hello from a print")
        from core.log import log
        log("routed 'x' -> (talk, x)")

        def boom():
            raise ValueError("thread went wrong")
        t = threading.Thread(target=boom, name="tester")
        t.start(); t.join()
        new = devlog.since(last)
        kinds = {(e.kind, e.text.splitlines()[0][:40]) for e in new}
        self.assertIn(("print", "hello from a print"), kinds)
        self.assertTrue(any(e.kind == "event" and "routed" in e.text for e in new))
        err = [e for e in new if e.kind == "error" and "thread went wrong" in e.text]
        self.assertTrue(err and "Traceback" in err[0].text)

    def test_classify(self):
        from core.devlog import classify
        self.assertEqual(classify("[_call_cerebras failed: 402]"), "error")
        self.assertEqual(classify("groq rate-limited, falling back"), "warning")
        self.assertEqual(classify("speech finished", "event"), "event")


class NoRepeatTests(unittest.TestCase):
    def test_repeated_sentences_are_removed(self):
        from ai.multi_provider import drop_repeats
        h = [{"role": "assistant", "content": "المدرسة زعقتلك في نص الفصل. ده زعّل، وعادي تحس كده. تحب نحكي؟"}]
        out, dropped = drop_repeats("المدرسة زعقتلك في نص الفصل. ده زعّل، وعادي تحس كده. "
                                    "تحب تقول حاجة للمعلمة؟", h)
        self.assertTrue(dropped)
        self.assertEqual(out, "تحب تقول حاجة للمعلمة؟")

    def test_new_reply_is_kept(self):
        from ai.multi_provider import drop_repeats
        h = [{"role": "assistant", "content": "Your teacher shouted. Why did she shout?"}]
        out, dropped = drop_repeats("I am listening. What happened after that?", h)
        self.assertFalse(dropped)
        self.assertEqual(out, "I am listening. What happened after that?")

    def test_ai_code_loads_fast(self):
        import subprocess, sys, time as _t
        t0 = _t.time()
        subprocess.run([sys.executable, "-c", "import ai.prompt_builder"], check=True,
                       capture_output=True)
        self.assertLess(_t.time() - t0, 4.0)        # the heavy Claude SDK is not loaded


if __name__ == "__main__":
    unittest.main()
