"""
Wanees TTS Engine — RELIABLE audio playback.
edge-tts → mp3 file → pygame mixer playback.
"""

import asyncio
import os
import re
import tempfile
import threading
import time
import database.db_manager as db


# Emoji / symbol ranges that TTS engines mispronounce or spell out one letter
# at a time. Stripped from the spoken text only — the on-screen text keeps them.
_EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF"
    "\U00002190-\U000021FF\U00002B00-\U00002BFF\U0000FE00-\U0000FE0F]+",
    flags=re.UNICODE,
)


def _clean_speech_text(text: str) -> str:
    """Strip emojis and markdown so the voice never spells symbols aloud."""
    if not text:
        return text
    text = _EMOJI_RE.sub(" ", text)
    for ch in ("*", "`", "#", "_", "~", "<", ">"):
        text = text.replace(ch, "")
    return re.sub(r"\s+", " ", text).strip()


VOICE_MAP = {
    "en": {"default": "en-US-JennyNeural",  "soft": "en-US-AnaNeural",   "slow": "en-US-AriaNeural"},
    "ar": {"default": "ar-EG-SalmaNeural",  "soft": "ar-EG-SalmaNeural", "slow": "ar-EG-ShakirNeural"},
    "de": {"default": "de-DE-TanjaNeural",  "soft": "de-DE-TanjaNeural", "slow": "de-DE-TanjaNeural"},
}

# Wanees (ونيس) is a masculine name and speaks about himself in the masculine,
# so the default voice is male. "robot_voice": "female" in app_config.json (or
# a per-child voice in the parent settings) switches back to the voices above.
VOICE_MAP_MALE = {
    "en": "en-US-AndrewNeural",
    "ar": "ar-EG-ShakirNeural",     # Egyptian Arabic
    "de": "de-DE-ChristophNeural",
}


def default_voice(lang: str) -> str:
    """The configured default voice for a language (before per-child override)."""
    if _load_tts_config().get("robot_voice", "male") != "female":
        return VOICE_MAP_MALE.get(lang, VOICE_MAP_MALE["en"])
    return VOICE_MAP.get(lang, VOICE_MAP["en"])["default"]


# ElevenLabs Egyptian voices (premium, much better than edge-tts)
# Users can set elevenlabs_voice_id in config.
ELEVEN_DEFAULT_VOICE = {
    "ar": "EXAVITQu4vr4xnSDxMaL",  # default fallback if no voice configured
    "en": "EXAVITQu4vr4xnSDxMaL",
    "de": "EXAVITQu4vr4xnSDxMaL",
}

TTS_STYLE_RATE = {
    "very_slow": "-30%",
    "soft":      "-15%",
    "normal":    "+0%",
}

# ── Mood ────────────────────────────────────────────────────────────────
# Every spoken line can carry a mood taken from the face expression that goes
# with it. The free neural voice has no acting styles, so a mood becomes a
# small change of speed and pitch; fixed phrases can also have a fully acted
# take recorded once with ElevenLabs (see cache_expressive()).
MOOD_PROSODY = {             # mood: (speed change in % points, pitch)
    "excited":   (12, "+16Hz"),
    "happy":     (6,  "+8Hz"),
    "surprised": (8,  "+12Hz"),
    "calm":      (0,  "+0Hz"),
    "comfort":   (-5, "-6Hz"),
    "sad":       (-8, "-10Hz"),
}
_EXPRESSION_MOOD = {
    "excited": "excited", "proud": "excited", "celebrate": "excited",
    "happy": "happy", "love": "happy", "surprised": "surprised",
    "calm": "calm", "sleepy": "calm", "neutral": "calm",
    "listening": "calm", "thinking": "calm",
    "comfort": "comfort", "worried": "comfort", "sad": "sad",
}
# Audio tags understood by ElevenLabs' v3 model.
ELEVEN_MOOD_TAG = {
    "excited":   "[excited]",
    "happy":     "[cheerfully]",
    "surprised": "[surprised]",
    "calm":      "[calm]",
    "comfort":   "[gently]",
    "sad":       "[sad]",
}
EXPRESSIVE_MODEL = "eleven_v3"
# Live replies: Flash v2.5 with the language code set. Round-trip test
# 2026-12-19 (ElevenLabs -> EgypTalk transcription, 8 Egyptian sentences,
# qa_logs/eleven_egyptian_roundtrip.log): Flash+ar 0.7% character errors at
# 0.60 s, Multilingual v2 1.3% at 0.74 s, Turbo v2.5 2.2% at 0.52 s (it
# misread "ستة"). Flash also costs half the credits per character.
LIVE_MODEL = "eleven_flash_v2_5"
# models that accept "language_code" (forces Arabic / English / German reading)
_LANG_CODE_MODELS = ("eleven_flash_v2_5", "eleven_turbo_v2_5")


def mood_for(expression: str) -> str:
    """Voice mood for a face expression ('calm' when unknown)."""
    return _EXPRESSION_MOOD.get((expression or "").strip().lower(), "calm")


def _shift_rate(rate: str, delta: int) -> str:
    try:
        value = int(rate.replace("%", "")) + delta
    except ValueError:
        return rate
    return f"{value:+d}%"


def _expressive_voice_key(cfg) -> str:
    return "expr:" + ((cfg.get("elevenlabs_voice_id") or "").strip() or "default")


_tts_lock = threading.Lock()
_pygame_initialized = False
_finish_callbacks = []

# Mark as initialized if pre-init was done in main()
try:
    import pygame
    if pygame.mixer.get_init():
        _pygame_initialized = True
except Exception:
    pass


def on_speech_finished(callback):
    """Register a callback that fires when current speech ends."""
    _finish_callbacks.append(callback)


def clear_finished_callbacks():
    _finish_callbacks.clear()


def _init_pygame():
    """Initialize pygame mixer once. Try multiple configs."""
    global _pygame_initialized
    if _pygame_initialized:
        return True
    try:
        import pygame
        # Try a robust config
        configs = [
            (44100, -16, 2, 1024),
            (24000, -16, 2, 512),
            (22050, -16, 1, 1024),
        ]
        for freq, size, ch, buf in configs:
            try:
                pygame.mixer.quit()  # ensure clean state
            except Exception:
                pass
            try:
                pygame.mixer.init(frequency=freq, size=size, channels=ch, buffer=buf)
                _pygame_initialized = True
                print(f"[pygame mixer ok @ {freq}Hz]")
                return True
            except Exception as e:
                print(f"[pygame mixer config {freq}Hz failed: {e}]")
                continue
        return False
    except Exception as e:
        print(f"[pygame import failed: {e}]")
        return False


def _detect_text_language(text: str) -> str:
    """Detect language from text characters (fallback when child not set)."""
    arabic_chars = sum(1 for c in text if '؀' <= c <= 'ۿ' or 'ݐ' <= c <= 'ݿ')
    if arabic_chars > len(text) * 0.15:
        return "ar"
    # German has ä, ö, ü, ß
    german_chars = sum(1 for c in text if c in 'äöüÄÖÜß')
    if german_chars > 0:
        return "de"
    return "en"


def _voice_matches_lang(voice_name: str, lang: str) -> bool:
    """Check if the voice name's locale matches the language."""
    if not voice_name:
        return False
    prefix = {"en": "en-", "ar": "ar-", "de": "de-"}.get(lang, "en-")
    return voice_name.startswith(prefix)


def speak(text: str, child_id: int = None, style: str = "soft", blocking: bool = False,
          force_lang: str = None, essential: bool = False, mood: str = None):
    """Speak text aloud. Auto-picks voice from text language.

    essential=True marks speech that must be heard even in quiet mode — the
    child's own AAC message, which is their voice.

    mood ("excited", "happy", "calm", "comfort") colours the voice. It is
    ignored when the parent chose slow speech or switched the lively voice off.
    """
    if not text or not text.strip():
        return
    try:
        from core.robot_state import get_state_machine
        if not get_state_machine().can_speak(essential):
            return            # quiet mode: Wanees stays silent
    except Exception:
        pass
    from core.audio_tags import strip_audio_tags
    tagged = _clean_speech_text(text)          # may hold "[gasps]"-style tags
    # Egyptian Arabic made easy to read aloud: numbers as Egyptian words,
    # Egyptian spelling, no symbols (speech/arabic_speech_text.py).
    from speech.arabic_speech_text import speakable_arabic
    tagged = speakable_arabic(tagged)
    text = strip_audio_tags(tagged)
    if not text:
        return

    # Determine the language to use
    lang = "en"
    if force_lang:
        lang = force_lang
    elif child_id:
        try:
            child = db.get_child(child_id)
            if child:
                lang = child.get("language", "en")
        except Exception:
            pass

    # Always cross-check with text content — if text contains Arabic but lang says English, switch
    detected = _detect_text_language(text)
    if detected != "en":
        # Trust detection over child setting (in case AI replied in different language)
        lang = detected

    # Pick voice based on FINAL language
    voice_name = default_voice(lang)

    # Allow override from saved settings ONLY if it matches the language
    if child_id:
        try:
            voice_settings = db.get_voice_settings(child_id) or {}
            stored_voice = voice_settings.get("voice_name")
            if stored_voice and _voice_matches_lang(stored_voice, lang):
                voice_name = stored_voice
            # the child's usual style replaces the default only: a screen that
            # asks for very slow speech (Calm Zone, bedtime story) must get it
            stored_style = voice_settings.get("voice_style")
            if stored_style and style == "soft":
                style = stored_style
        except Exception:
            pass

    try:        # a parent can slow all of Wanees's speech down for this child
        if child_id and db.get_robot_prefs(child_id).get("interaction_speed") == "slow":
            style = "very_slow"
    except Exception:
        pass
    rate = TTS_STYLE_RATE.get(style, "-15%")

    lively = True
    try:
        if child_id:
            lively = bool(db.get_robot_prefs(child_id).get("expressive_voice", True))
    except Exception:
        pass
    # acted takes and mood both give way to the parent's sensory choices
    acted = lively and style != "very_slow"
    if not acted or mood not in MOOD_PROSODY:
        mood = None
    pitch = "+0Hz"
    if mood:
        delta, pitch = MOOD_PROSODY[mood]
        rate = _shift_rate(rate, delta)

    args = (text, voice_name, rate, pitch, mood, acted, tagged)
    if blocking:
        _do_speak(*args)
    else:
        threading.Thread(target=_do_speak, args=args, daemon=True).start()


def _do_speak(text, voice, rate, pitch="+0Hz", mood=None, acted=False, tagged=None):
    """Generate audio with best available TTS and play with pygame."""
    if not _tts_lock.acquire(blocking=False):
        return
    try:
        # Order: acted take on disk -> cached phrase -> ElevenLabs (restricted:
        # off unless the developer allows it) -> Azure -> edge-tts -> pyttsx3.
        # "tts_preferred": "edge" in app_config.json keeps ElevenLabs off.
        cfg = _load_tts_config()
        tts_pref = cfg.get("tts_preferred", "auto")
        eleven_key = (cfg.get("elevenlabs_api_key") or "").strip()
        try:
            from core.provider_control import enabled_in
        except Exception:
            def enabled_in(_cfg, _key):   # control unavailable -> treat as ON
                return True
        from speech import phrase_cache

        # 0) An acted take of this exact phrase, recorded ahead of time with
        #    ElevenLabs (scripts/build_expressive_voice.py). Plays from disk:
        #    no key, no internet and no monthly allowance needed at this point.
        if acted and cfg.get("expressive_takes", True):
            take = phrase_cache.get(text, _expressive_voice_key(cfg), "take")
            if take:
                _play_with_pygame(take)
                return

        # 1) Cached phrase — instant, and it is what keeps the voice working
        #    with no internet at all.
        # ElevenLabs speaks every live reply whenever its switch is on and a
        # key is set; "tts_preferred": "edge" keeps it off. After a quota or
        # key error it rests for a while (see _eleven_resting) and the free
        # neural voice takes over, instead of failing on every sentence.
        eleven_on = bool(eleven_key and enabled_in(cfg, "tts_elevenlabs")
                         and tts_pref != "edge" and not _eleven_resting())
        cache_voice = ("eleven:" + (cfg.get("elevenlabs_voice_id") or "default")
                       if eleven_on else voice)
        # Live replies use the fast model (Turbo v2.5 answers in under a
        # second; the acting v3 model takes 4-10 s, far too long for a child
        # waiting for an answer). Acting live is an opt-in ("live_acting");
        # fixed phrases still get v3 acting from the pre-recorded takes above.
        eleven_text = text
        eleven_cfg = dict(cfg, elevenlabs_model=cfg.get("elevenlabs_live_model", LIVE_MODEL))
        if eleven_on and acted and cfg.get("live_acting", False):
            tagged = tagged or text
            lead = ELEVEN_MOOD_TAG.get(mood, "") if mood else ""
            eleven_text = tagged if tagged.lstrip().startswith("[") else f"{lead} {tagged}".strip()
            eleven_cfg = dict(cfg, elevenlabs_model=cfg.get("elevenlabs_expressive_model",
                                                            EXPRESSIVE_MODEL))
            cache_voice = "expr-live:" + (cfg.get("elevenlabs_voice_id") or "default")
        # the mood is part of the cache key; a plain take of the same phrase
        # (the pre-generated offline set) is still better than waiting
        rate_key = rate if pitch == "+0Hz" else f"{rate}{pitch}"
        plain_rate = _shift_rate(rate, -MOOD_PROSODY[mood][0]) if mood else rate
        cache_text = eleven_text if eleven_on else text
        cached = (phrase_cache.get(cache_text, cache_voice, rate_key)
                  or phrase_cache.get(cache_text, cache_voice, plain_rate))
        if cached:
            _play_with_pygame(cached)
            return

        if eleven_on:
            try:
                mp3 = _generate_elevenlabs_mp3(eleven_text, eleven_key, eleven_cfg)
                if mp3 and os.path.exists(mp3):
                    phrase_cache.put(mp3, cache_text, cache_voice, rate_key)
                    _play_with_pygame(mp3)
                    try: os.unlink(mp3)
                    except Exception: pass
                    return
            except Exception as e:
                print(f"[ElevenLabs failed: {e}, falling back to edge-tts]")
                msg = str(e)
                # out of characters / bad key / not allowed: won't fix itself
                # in the next sentence — rest for 30 minutes
                if any(f"HTTP {c}" in msg for c in ("401", "402", "403", "429")):
                    _rest_eleven(30 * 60)

        # Azure AI Speech (recommended voice: ar-EG Salma / en-US Ava /
        # de-DE Katja, configurable). Skipped when no Azure key is set.
        if enabled_in(cfg, "tts_azure"):
            try:
                from speech import azure_speech
                if azure_speech.available(cfg):
                    lang = (voice or "en").split("-")[0]
                    az_voice = "azure:" + azure_speech.voice_for(lang, cfg)
                    mp3_path = (phrase_cache.get(text, az_voice, rate_key)
                                or phrase_cache.get(text, az_voice, plain_rate))
                    if mp3_path:
                        _play_with_pygame(mp3_path)
                        return
                    audio = azure_speech.synthesize(text, lang, cfg, rate=rate,
                                                    pitch=pitch)
                    if audio:
                        import tempfile
                        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
                        tmp.write(audio)
                        tmp.close()
                        phrase_cache.put(tmp.name, text, az_voice, rate_key)
                        _play_with_pygame(tmp.name)
                        try: os.unlink(tmp.name)
                        except Exception: pass
                        return
            except Exception as e:
                print(f"[Azure TTS failed: {e}, falling back to edge-tts]")

        # edge-tts
        if enabled_in(cfg, "tts_edge"):
            try:
                # an edge-tts phrase cached earlier still serves when ElevenLabs
                # is configured but unreachable
                mp3_path = (phrase_cache.get(text, voice, rate_key)
                            or phrase_cache.get(text, voice, plain_rate))
                fresh = mp3_path is None
                if fresh:
                    mp3_path = _generate_edge_tts_mp3(text, voice, rate, pitch)
                if mp3_path and os.path.exists(mp3_path):
                    if not fresh:
                        _play_with_pygame(mp3_path)
                        return
                    phrase_cache.put(mp3_path, text, voice, rate_key)
                    _play_with_pygame(mp3_path)
                    try: os.unlink(mp3_path)
                    except Exception: pass
                    return
            except Exception as e:
                print(f"[edge-tts failed: {e}, falling back to pyttsx3]")

        # offline Windows voice (pyttsx3)
        if enabled_in(cfg, "tts_pyttsx3"):
            _speak_pyttsx3(text)
    finally:
        _tts_lock.release()
        for cb in list(_finish_callbacks):
            try: cb()
            except Exception: pass


def cache_phrase(text: str, lang: str, style: str = "soft") -> str:
    """Synthesise a phrase into the offline cache without playing it.

    Returns "exists", "cached" or "failed". Used by
    scripts/prewarm_speech_cache.py so the fixed vocabulary (AAC replies,
    game prompts) keeps its natural voice with no internet.
    """
    from speech import phrase_cache
    text = _clean_speech_text(text)
    if not text:
        return "failed"
    voice, rate = default_voice(lang), TTS_STYLE_RATE.get(style, "-15%")
    if phrase_cache.get(text, voice, rate):
        return "exists"
    mp3 = None
    for attempt in range(3):            # the service occasionally returns no audio
        mp3 = _generate_edge_tts_mp3(text, voice, rate)
        if mp3 and os.path.exists(mp3) and os.path.getsize(mp3) > 0:
            break
        mp3 = None
        time.sleep(1.5 * (attempt + 1))
    if not mp3:
        return "failed"
    ok = phrase_cache.put(mp3, text, voice, rate)
    try:
        os.unlink(mp3)
    except OSError:
        pass
    return "cached" if ok else "failed"


def cache_expressive(text: str, mood: str, voice_id: str = None, out_path: str = None) -> str:
    """Record one acted take of a fixed phrase with ElevenLabs (not played).

    Returns "exists", "cached" or "failed: <why>". The take is stored in the
    phrase cache under the ElevenLabs voice, so it plays later with no key
    and no internet. With out_path the audio is written there instead (used
    for listening samples) and the cache is left alone.
    """
    from speech import phrase_cache
    text = _clean_speech_text(text)
    if not text:
        return "failed: empty"
    cfg = dict(_load_tts_config())
    key = (cfg.get("elevenlabs_api_key") or "").strip()
    if not key:
        return "failed: no ElevenLabs key"
    if voice_id:
        cfg["elevenlabs_voice_id"] = voice_id
    cache_voice = _expressive_voice_key(cfg)
    if not out_path and phrase_cache.get(text, cache_voice, "take"):
        return "exists"
    cfg["elevenlabs_model"] = cfg.get("elevenlabs_expressive_model", EXPRESSIVE_MODEL)
    tag = ELEVEN_MOOD_TAG.get(mood, "")
    try:
        mp3 = _generate_elevenlabs_mp3(f"{tag} {text}".strip(), key, cfg, stability=0.5)
    except Exception as e:
        return f"failed: {str(e)[:160]}"
    try:
        if out_path:
            import shutil
            shutil.copyfile(mp3, out_path)
            return "cached"
        return "cached" if phrase_cache.put(mp3, text, cache_voice, "take") else "failed: too long"
    finally:
        try:
            os.unlink(mp3)
        except OSError:
            pass


def _load_tts_config():
    try:
        import json
        from pathlib import Path
        from core.secrets import merge_secrets
        with open(Path(__file__).parent.parent / "config" / "app_config.json",
                  encoding="utf-8") as f:
            return merge_secrets(json.load(f))
    except Exception:
        return {}


_eleven_rest_until = 0.0


def _rest_eleven(seconds):
    global _eleven_rest_until
    import time
    _eleven_rest_until = time.time() + seconds


def _eleven_resting() -> bool:
    import time
    return time.time() < _eleven_rest_until


def _generate_elevenlabs_mp3(text, api_key, cfg, stability=0.55):
    """ElevenLabs TTS — premium quality Arabic via Multilingual v2 model."""
    import requests, tempfile
    voice_id = cfg.get("elevenlabs_voice_id", "").strip()
    if not voice_id:
        # Default voice
        voice_id = "EXAVITQu4vr4xnSDxMaL"
    model_id = cfg.get("elevenlabs_model", "eleven_multilingual_v2")
    body = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": 0.85,
            "style": 0.40,
            "use_speaker_boost": True,
        },
    }
    if model_id in _LANG_CODE_MODELS:
        body["language_code"] = _detect_text_language(text)
    resp = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        json=body,
        timeout=12,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"ElevenLabs HTTP {resp.status_code}: {resp.text[:120]}")
    tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tmp.write(resp.content)
    tmp.close()
    return tmp.name


def _generate_edge_tts_mp3(text, voice, rate, pitch="+0Hz") -> str:
    """Generate mp3 with edge-tts, return file path."""
    try:
        import edge_tts
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)

            async def gen():
                tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
                tmp.close()
                communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
                await communicate.save(tmp.name)
                return tmp.name

            return loop.run_until_complete(gen())
        finally:
            loop.close()
    except Exception as e:
        print(f"[edge-tts gen error: {e}]")
        return None


def _play_with_pygame(path):
    """Play mp3 via pygame mixer (reliable on Windows)."""
    if not _init_pygame():
        return
    try:
        import pygame
        from audio.audio_manager import get_audio
        audio = get_audio()
        # Stop any prior speech; music ducks and effects give way while we talk
        pygame.mixer.music.stop()
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(audio.speech_volume())
        audio.begin_speech()
        try:
            pygame.mixer.music.play()
            # Wait until playback finishes
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
        finally:
            audio.end_speech()
            try:
                pygame.mixer.music.unload()     # release the file (cache/temp)
            except Exception:
                pass
    except Exception as e:
        print(f"[pygame play error: {e}]")


def _speak_pyttsx3(text):
    """Final fallback: Windows SAPI via pyttsx3."""
    try:
        import pyttsx3
        engine = pyttsx3.init()
        engine.setProperty('rate', 150)
        try:
            from audio.audio_manager import get_audio
            engine.setProperty('volume', get_audio().speech_volume())
        except Exception:
            engine.setProperty('volume', 0.7)
        engine.say(text)
        engine.runAndWait()
        engine.stop()
    except Exception as e:
        print(f"[pyttsx3 error: {e}]")


def stop_speaking():
    """Stop current playback."""
    try:
        import pygame
        if _pygame_initialized:
            pygame.mixer.music.stop()
    except Exception:
        pass


def get_available_voices(lang="en"):
    try:
        import edge_tts
        async def _get():
            voices = await edge_tts.list_voices()
            prefix = {"en": "en", "ar": "ar", "de": "de"}.get(lang, "en")
            return [v for v in voices if v["Locale"].startswith(prefix)]
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            return loop.run_until_complete(_get())
        finally:
            loop.close()
    except Exception:
        return []
