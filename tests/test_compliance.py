"""Tests for the recommended-stack / compliance changes (QA phase, 2026-12-19).

Everything external is MOCKED here: these tests check our own code (request
shape, fall-through, privacy rules). They are NOT evidence that a real
provider works — real connection tests live in scripts/api_connection_test.py
and report BLOCKED when no key is configured.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import make_child

import database.db_manager as db


class PrivacyDefaultsTests(unittest.TestCase):
    def test_everything_sensitive_is_off_before_a_parent_agrees(self):
        cid = make_child("en", "NoConsent", consent=False)
        p = db.get_robot_prefs(cid)
        for key in ("microphone_enabled", "camera_enabled", "cloud_ai_enabled",
                    "cloud_vision_enabled", "remember_conversations",
                    "emotion_observation"):
            self.assertFalse(p[key], key)
        from ui.consent_dialog import needs_consent
        self.assertTrue(needs_consent(cid))

    def test_consent_is_recorded_with_time_and_only_the_chosen_switches(self):
        from ui.consent_dialog import needs_consent, record_consent
        cid = make_child("en", "Consent", consent=False)
        record_consent(cid, {"microphone_enabled": True, "cloud_ai_enabled": False})
        p = db.get_robot_prefs(cid)
        self.assertTrue(p["microphone_enabled"])
        self.assertFalse(p["cloud_ai_enabled"])
        self.assertFalse(p["camera_enabled"])
        self.assertTrue(p["guardian_consent"])
        self.assertFalse(needs_consent(cid))

    def test_cloud_ai_off_answers_locally_and_sends_nothing(self):
        from ai import multi_provider as mp
        cid = make_child("en", "Local", consent=False)
        with mock.patch.object(mp, "_call_anthropic") as claude, \
                mock.patch.object(mp, "_call_groq") as groq:
            r = mp.get_wanees_response("I like trains", cid)
        self.assertTrue(r.get("reply"))
        claude.assert_not_called()
        groq.assert_not_called()


class PinTests(unittest.TestCase):
    def test_pin_is_salted_and_verifies(self):
        a, b = db.hash_pin("1234"), db.hash_pin("1234")
        self.assertTrue(a.startswith("pbkdf2$"))
        self.assertNotEqual(a, b)                       # different salt each time
        pid = db.create_parent("P", "mother", "4321")
        self.assertTrue(db.verify_parent_pin(pid, "4321"))
        self.assertFalse(db.verify_parent_pin(pid, "0000"))

    def test_old_unsalted_hash_still_works_and_is_upgraded(self):
        import hashlib
        pid = db.create_parent("Old", "father", "1111")
        legacy = hashlib.sha256(b"1111").hexdigest()
        db.update_parent(pid, pin_hash=legacy)
        self.assertTrue(db.verify_parent_pin(pid, "1111"))
        self.assertTrue(db.get_parent(pid)["pin_hash"].startswith("pbkdf2$"))
        self.assertTrue(db.verify_parent_pin(pid, "1111"))


class ProviderPolicyTests(unittest.TestCase):
    def test_restricted_providers_are_off_unless_the_developer_allows_them(self):
        from core.provider_control import enabled_in, RESTRICTED_PROVIDERS
        cfg = {"providers_enabled": {k: True for k in RESTRICTED_PROVIDERS}}
        for key in RESTRICTED_PROVIDERS:
            self.assertFalse(enabled_in(cfg, key), key)
        cfg["dev_allow_restricted_providers"] = True
        for key in RESTRICTED_PROVIDERS:
            self.assertTrue(enabled_in(cfg, key), key)
        self.assertTrue(enabled_in({}, "ai_anthropic"))
        self.assertTrue(enabled_in({}, "ai_groq"))

    def test_chain_puts_child_safe_providers_first(self):
        from ai.multi_provider import provider_chain
        self.assertEqual(provider_chain("anthropic")[:3], ["anthropic", "groq", "openai"])
        self.assertEqual(provider_chain("groq")[:2], ["groq", "anthropic"])
        chain = provider_chain("gemini")          # chosen first, but enabled_in skips it
        self.assertEqual(chain[0], "gemini")
        self.assertEqual(set(chain), {"anthropic", "groq", "openai", "ollama",
                                      "cerebras", "gemini", "openrouter"})

    def test_gemini_is_never_called_for_a_child_by_default(self):
        from ai import multi_provider as mp
        cid = make_child("en", "Chain")
        cfg = {"ai_provider": "gemini", "gemini_api_key": "fake",
               "providers_enabled": {"ai_gemini": True}}
        called = []

        def _call_anthropic(*a):
            called.append("anthropic")

        def _call_groq(*a):
            called.append("groq")
            return {"reply": "Hello!", "face_expression": "happy"}
        mp.reset_provider_breakers()
        with mock.patch.object(mp, "_load_config", return_value=cfg), \
                mock.patch("google.generativeai.GenerativeModel") as gem, \
                mock.patch.object(mp, "_call_anthropic", _call_anthropic), \
                mock.patch.object(mp, "_call_groq", _call_groq):
            r = mp.get_wanees_response("hi wanees", cid)
        gem.assert_not_called()
        self.assertEqual(called, ["anthropic", "groq"])
        self.assertEqual(r["reply"], "Hello!")


class ClaudeClientTests(unittest.TestCase):
    """MOCKED Anthropic SDK: checks the request we build, not the real API."""

    def _run(self, model):
        from ai import claude_client
        import anthropic
        cfg = {"anthropic_api_key": "test-key", "anthropic_model": model}
        fake_msg = mock.Mock(stop_reason="end_turn",
                             content=[mock.Mock(type="thinking"),
                                      mock.Mock(type="text", text='{"reply":"hi"}')])
        client = mock.Mock()
        client.messages.create.return_value = fake_msg
        client.beta.messages.create.return_value = fake_msg
        with mock.patch.object(anthropic, "Anthropic", return_value=client):
            text = claude_client.complete("SYS", [{"role": "user", "content": "x"}], cfg)
        return text, client

    def test_default_model_is_haiku_5_5(self):
        from ai import claude_client
        self.assertEqual(claude_client.DEFAULT_MODEL, "claude-haiku-5-5")
        self.assertEqual(claude_client._model({}), "claude-haiku-5-5")
        self.assertEqual(claude_client._model({"anthropic_model": "claude-3-opus"}),
                         "claude-haiku-5-5")

    def test_haiku_request_has_no_fallbacks_and_no_sampling_params(self):
        text, client = self._run("claude-haiku-5-5")
        self.assertEqual(text, '{"reply":"hi"}')       # thinking block skipped by type
        kwargs = client.messages.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "claude-haiku-5-5")
        self.assertEqual(kwargs["output_config"], {"effort": "low"})
        for bad in ("fallbacks", "betas", "temperature", "top_p", "top_k", "thinking"):
            self.assertNotIn(bad, kwargs)
        client.beta.messages.create.assert_not_called()

    def test_opus_keeps_the_server_side_fallback(self):
        _, client = self._run("claude-opus-5-5")
        kwargs = client.beta.messages.create.call_args.kwargs
        self.assertEqual(kwargs["fallbacks"], "default")
        self.assertIn("server-side-fallback-2026-07-01", kwargs["betas"])

    def test_refusal_returns_none_so_the_chain_moves_on(self):
        from ai import claude_client
        import anthropic
        client = mock.Mock()
        client.messages.create.return_value = mock.Mock(stop_reason="refusal", content=[])
        with mock.patch.object(anthropic, "Anthropic", return_value=client):
            self.assertIsNone(claude_client.complete(
                "S", [{"role": "user", "content": "x"}],
                {"anthropic_api_key": "k"}))

    def test_no_key_means_not_available(self):
        from ai import claude_client
        self.assertFalse(claude_client.available({}))
        self.assertIsNone(claude_client.complete("S", [], {}))


class SafetyFilterTests(unittest.TestCase):
    def test_word_boundaries(self):
        from ai.safety_filter import InputSafetyFilter as I
        self.assertFalse(I.is_blocked("I learned new skills today"))
        self.assertFalse(I.is_blocked("my dad does the skiing"))
        self.assertTrue(I.is_blocked("I want to kill it"))
        self.assertTrue(I.is_blocked("عايز اموت"))
        self.assertTrue(I.is_blocked("Ich will sterben"))

    def test_parent_alert_comes_from_what_the_child_said(self):
        from ai.safety_filter import OutputSafetyFilter as O
        r = O.check({"reply": "Tell me more about it."}, "en", "my uncle hits me")
        self.assertTrue(r["parent_alert"])
        r = O.check({"reply": "Tell me more."}, "ar", "بابا بيضربني")
        self.assertTrue(r["parent_alert"])
        r = O.check({"reply": "Cool!"}, "en", "I like trains")
        self.assertFalse(r.get("parent_alert", False))


class AzureSpeechTests(unittest.TestCase):
    """MOCKED HTTP: checks request shape and fall-through, not Azure itself."""

    def test_blocked_without_credentials(self):
        from speech import azure_speech as az
        self.assertFalse(az.available({}))
        self.assertIsNone(az.synthesize("hi", "en", {}))
        self.assertEqual(az.transcribe("nope.wav", "ar", {}), "")
        self.assertEqual(az.connection_test({})["status"], "BLOCKED")

    def test_voices_and_ssml(self):
        from speech import azure_speech as az
        self.assertEqual(az.voice_for("ar", {}), "ar-EG-SalmaNeural")
        self.assertEqual(az.voice_for("en-US", {}), "en-US-AvaNeural")
        self.assertEqual(az.voice_for("de", {}), "de-DE-KatjaNeural")
        self.assertEqual(az.voice_for("ar", {"robot_voice": "male"}), "ar-EG-ShakirNeural")
        x = az.ssml("a < b & c", "ar-EG-SalmaNeural")
        self.assertIn("a &lt; b &amp; c", x)
        self.assertIn('xml:lang="ar-EG"', x)

    def test_tts_and_stt_requests(self):
        import wave
        from speech import azure_speech as az
        cfg = {"azure_speech_api_key": "k", "azure_speech_region": "westeurope"}
        ok = mock.Mock(status_code=200, content=b"MP3")
        with mock.patch("requests.post", return_value=ok) as post:
            self.assertEqual(az.synthesize("Hallo", "de", cfg), b"MP3")
        url = post.call_args.args[0]
        self.assertEqual(url, "https://westeurope.tts.speech.microsoft.com/cognitiveservices/v1")
        self.assertIn(b"de-DE-KatjaNeural", post.call_args.kwargs["data"])

        wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False); wav.close()
        with wave.open(wav.name, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(16000)
            wf.writeframes(b"\0\0" * 1600)
        heard = mock.Mock(status_code=200)
        heard.json.return_value = {"RecognitionStatus": "Success", "DisplayText": "أهلا"}
        with mock.patch("requests.post", return_value=heard) as post:
            self.assertEqual(az.transcribe(wav.name, "ar", cfg), "أهلا")
        self.assertEqual(post.call_args.kwargs["params"]["language"], "ar-EG")
        os.unlink(wav.name)


class SpeechOrderTests(unittest.TestCase):
    def test_recommended_listening_order(self):
        from speech import stt_engine
        with mock.patch.object(stt_engine, "_cfg", return_value={}):
            self.assertEqual(stt_engine.stt_order("ar")[:2], ["egyptalk", "azure"])
            self.assertEqual(stt_engine.stt_order("en")[:2], ["azure", "whisper"])

    def test_scribe_is_never_called_by_default(self):
        from speech import stt_engine
        w = stt_engine.STTWorker.__new__(stt_engine.STTWorker)
        with mock.patch("core.provider_control._load", return_value={}), \
                mock.patch.object(stt_engine.STTWorker, "_try_elevenlabs") as scribe, \
                mock.patch.object(stt_engine.STTWorker, "_try_google") as google:
            self.assertEqual(w.run_engine("elevenlabs", "x.wav"), "")
            self.assertEqual(w.run_engine("google", "x.wav"), "")
        scribe.assert_not_called()
        google.assert_not_called()

    def test_egyptalk_paths_are_not_tied_to_one_windows_user(self):
        from speech import egyptalk
        self.assertNotIn("Seif", egyptalk.DEFAULT_PYTHON.replace(str(Path.home()), "~"))
        if sys.platform != "win32":
            self.assertTrue(egyptalk.DEFAULT_PYTHON.endswith("bin/python"))


class SecretsTests(unittest.TestCase):
    def test_environment_keys_are_used_but_never_written_to_files(self):
        from core import secrets
        env = tempfile.NamedTemporaryFile(suffix=".env", delete=False); env.close()
        with mock.patch.object(secrets, "ENV_PATH", Path(env.name)), \
                mock.patch.dict(os.environ, {"AZURE_SPEECH_KEY": "from-env",
                                             "AZURE_SPEECH_REGION": "westeurope"}):
            cfg = secrets.merge_secrets({})
            self.assertEqual(cfg["azure_speech_api_key"], "from-env")
            self.assertEqual(cfg["azure_speech_region"], "westeurope")
            clean = secrets.strip_secrets(cfg)
            self.assertEqual(clean["azure_speech_api_key"], "")
            self.assertNotIn("from-env", Path(env.name).read_text(encoding="utf-8"))
        os.unlink(env.name)

    def test_config_file_holds_no_keys(self):
        import json
        cfg = json.loads((Path(__file__).parent.parent / "config" /
                          "app_config.json").read_text(encoding="utf-8"))
        for k, v in cfg.items():
            if k.endswith("_api_key"):
                self.assertEqual(v, "", k)


class ExpressionWordingTests(unittest.TestCase):
    def test_camera_never_tells_the_child_what_they_feel(self):
        src = (Path(__file__).parent.parent / "ui" / "live_camera.py").read_text(encoding="utf-8")
        self.assertNotIn("feeling sad", src)
        self.assertNotIn('"neutral": "calm"', src)
        self.assertNotIn('"neutral": "Calm', src)

    def test_cloud_vision_prompt_is_not_clinical(self):
        from vision import vlm_emotion
        self.assertNotIn("clinical.", vlm_emotion.VLM_PROMPT)
        self.assertIn("Do NOT claim to know what", vlm_emotion.VLM_PROMPT)

    def test_prompt_discloses_wanees_is_not_a_person(self):
        from ai.prompt_builder import build_system_prompt
        cid = make_child("en", "Disclose")
        text = build_system_prompt(db.get_child(cid), {}, {}, "neutral", "home", "none")
        self.assertIn("not a person", text)


class DatabaseExtrasTests(unittest.TestCase):
    def test_backup_is_a_readable_copy(self):
        import sqlite3
        out = tempfile.mkdtemp()
        path = db.backup_database(out)
        conn = sqlite3.connect(path)
        n = conn.execute("SELECT COUNT(*) FROM children").fetchone()[0]
        conn.close()
        self.assertGreaterEqual(n, 0)

    def test_history_indexes_exist(self):
        conn = db.get_connection()
        names = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'")}
        conn.close()
        self.assertIn("idx_chat_logs_child_time", names)
        self.assertIn("idx_emotion_logs_child_time", names)


if __name__ == "__main__":
    unittest.main()


class EgyptianVoiceTests(unittest.TestCase):
    def test_numbers_and_spelling_become_speakable_egyptian(self):
        from speech.arabic_speech_text import speakable_arabic as s
        self.assertEqual(s("الساعة ٦ هنروح النادي"), "الساعة ستة هنروح النادي.")
        self.assertEqual(s("استنى 5 دقايق"), "استنى خمس دقايق.")
        self.assertEqual(s("الساعة 7:30"), "الساعة سبعة ونص.")
        self.assertIn("تلاتة", s("عندك ثلاثة كروت"))
        self.assertEqual(s("Hello 5"), "Hello 5")          # non-Arabic untouched

    def test_one_restricted_provider_can_be_allowed_alone(self):
        from core.provider_control import enabled_in
        cfg = {"allowed_restricted_providers": ["tts_elevenlabs"]}
        self.assertTrue(enabled_in(cfg, "tts_elevenlabs"))
        self.assertFalse(enabled_in(cfg, "stt_elevenlabs"))   # child audio stays local
        self.assertFalse(enabled_in(cfg, "ai_gemini"))

    def test_flash_request_carries_the_language_code(self):
        from speech import tts_engine as t
        ok = mock.Mock(status_code=200, content=b"MP3")
        with mock.patch("requests.post", return_value=ok) as post:
            path = t._generate_elevenlabs_mp3("أهلاً يا مريم.", "k",
                                              {"elevenlabs_voice_id": "V",
                                               "elevenlabs_model": "eleven_flash_v2_5"})
        os.unlink(path)
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model_id"], "eleven_flash_v2_5")
        self.assertEqual(body["language_code"], "ar")
        self.assertEqual(t.LIVE_MODEL, "eleven_flash_v2_5")

    def test_prompt_asks_for_speakable_egyptian(self):
        from ai.prompt_builder import build_system_prompt
        cid = make_child("ar", "مريم")
        text = build_system_prompt(db.get_child(cid), {}, {}, "neutral", "home", "none")
        self.assertIn("READ ALOUD BY A VOICE", text)
        self.assertIn("Numbers and times as Egyptian words", text)
