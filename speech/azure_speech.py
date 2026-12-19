"""Azure AI Speech — speech-to-text and text-to-speech over REST.

The recommended stack (reports/WANEES AI technology stack.md) uses Azure for
English and German listening, as the fallback for Egyptian Arabic listening
(after the offline EgypTalk model), and for Wanees's voice in all three
languages.

Credentials (never stored in app_config.json, never printed):
    AZURE_SPEECH_KEY     environment variable, or azure_speech_api_key in .env
    AZURE_SPEECH_REGION  environment variable, or azure_speech_region in the
                         config (e.g. "westeurope")

Without both, every function returns "" / None so the caller falls through
to the next engine — nothing is faked.

Note: Azure's Code of Conduct forbids inferring emotion from speech or faces,
so this module only transcribes and speaks; it never labels feelings.
"""
from __future__ import annotations

import time
from xml.sax.saxutils import escape

# Default voices — female, one per language. Override any of them in the
# config under "azure_tts_voices": {"ar": "...", "en": "...", "de": "..."}.
DEFAULT_VOICES = {
    "ar": "ar-EG-SalmaNeural",     # Egyptian Arabic, female
    "en": "en-US-AvaNeural",       # American English, female
    "de": "de-DE-KatjaNeural",     # German, female
}

# Used when the parent chose a boy's voice ("robot_voice": "male").
MALE_VOICES = {
    "ar": "ar-EG-ShakirNeural",
    "en": "en-US-AndrewNeural",
    "de": "de-DE-ConradNeural",
}

STT_LOCALES = {"ar": "ar-EG", "en": "en-US", "de": "de-DE"}

_TIMEOUT = 20


def credentials(cfg: dict) -> tuple:
    """(key, region) or ("", "") when Azure is not set up."""
    key = (cfg.get("azure_speech_api_key") or "").strip()
    region = (cfg.get("azure_speech_region") or "").strip().lower()
    if not key or not region:
        return "", ""
    return key, region


def available(cfg: dict) -> bool:
    return all(credentials(cfg))


def _lang(code: str) -> str:
    return (code or "en").split("-")[0].lower()


def voice_for(lang: str, cfg: dict) -> str:
    custom = (cfg.get("azure_tts_voices") or {}).get(_lang(lang))
    if custom:
        return custom
    table = MALE_VOICES if cfg.get("robot_voice") == "male" else DEFAULT_VOICES
    return table.get(_lang(lang), table["en"])


def ssml(text: str, voice: str, rate: str = "0%", pitch: str = "0%") -> str:
    locale = "-".join(voice.split("-")[:2])
    return (
        f'<speak version="1.0" xml:lang="{locale}" '
        f'xmlns="http://www.w3.org/2001/10/synthesis">'
        f'<voice name="{escape(voice)}">'
        f'<prosody rate="{rate}" pitch="{pitch}">{escape(text)}</prosody>'
        f"</voice></speak>"
    )


def synthesize(text: str, lang: str, cfg: dict, rate: str = "0%",
               pitch: str = "0%") -> bytes | None:
    """MP3 bytes of Wanees saying `text`, or None if Azure is unavailable."""
    key, region = credentials(cfg)
    if not key or not (text or "").strip():
        return None
    import requests
    voice = voice_for(lang, cfg)
    resp = requests.post(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "wanees-companion",
        },
        data=ssml(text, voice, rate, pitch).encode("utf-8"),
        timeout=_TIMEOUT,
    )
    if resp.status_code != 200 or not resp.content:
        raise RuntimeError(f"Azure TTS HTTP {resp.status_code}")
    return resp.content


def transcribe(wav_path: str, lang: str, cfg: dict) -> str:
    """Text heard in a 16-bit PCM WAV file (up to 60 s), "" if unavailable."""
    key, region = credentials(cfg)
    if not key:
        return ""
    import requests
    import wave
    with wave.open(wav_path, "rb") as wf:
        rate = wf.getframerate()
    locale = STT_LOCALES.get(_lang(lang), "en-US")
    with open(wav_path, "rb") as f:
        audio = f.read()
    resp = requests.post(
        f"https://{region}.stt.speech.microsoft.com/speech/recognition/"
        f"conversation/cognitiveservices/v1",
        params={"language": locale, "format": "simple", "profanity": "masked"},
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Content-Type": f"audio/wav; codecs=audio/pcm; samplerate={rate}",
            "Accept": "application/json",
        },
        data=audio,
        timeout=_TIMEOUT,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Azure STT HTTP {resp.status_code}")
    data = resp.json()
    if data.get("RecognitionStatus") != "Success":
        return ""
    return (data.get("DisplayText") or "").strip()


def connection_test(cfg: dict) -> dict:
    """Safe check used by scripts/api_connection_test.py: one short TTS call.
    Returns {"status": "PASS"|"FAIL"|"BLOCKED", "detail": ...}; no key text."""
    if not available(cfg):
        return {"status": "BLOCKED",
                "detail": "AZURE_SPEECH_KEY / AZURE_SPEECH_REGION not set"}
    t0 = time.time()
    try:
        audio = synthesize("Hi", "en", cfg)
        return {"status": "PASS" if audio else "FAIL",
                "detail": f"{len(audio or b'')} bytes in {time.time() - t0:.2f}s"}
    except Exception as e:
        return {"status": "FAIL", "detail": str(e)[:120]}
