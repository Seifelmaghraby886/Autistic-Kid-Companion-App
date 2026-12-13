"""
INTEGRATION PREPARATION — not wired into ARIA yet (the main TTS is untouched).

Shows how ARIA could speak Arabic with Gemini 3.8 TTS:
  * streaming: start playing after the first chunk (~1-2 s) instead of waiting
    for the whole sentence;
  * the spoken words and the delivery style kept apart (speech_metadata);
  * every failure classified, and a fallback chain so the child always hears
    something: Gemini -> ElevenLabs -> edge-tts -> offline voice;
  * English and German keep their current voices (only Arabic changes).

Run a demo (needs GEMINI_API_KEY):
    python integration_example.py "أهلاً يا بطل! عامل إيه النهارده؟"
"""
import base64
import os
import queue
import sys
import threading
import time

ARABIC = {"model": "gemini-3.8-flash-tts",           # or gemini-3.8-flash-lite-tts (cheaper, faster)
          "voice": "ar-eg-assistant-12",             # PLACEHOLDER — set to the voice you choose
          "style": "warm, friendly and patient young Cairene woman talking to a small child, "
                   "natural everyday Egyptian Arabic"}
SAMPLE_RATE = 24000                                  # Gemini returns 24 kHz mono 16-bit PCM


class GeminiArabicVoice:
    """Speak Arabic with Gemini TTS, streaming. Raises on failure so the caller can fall back."""

    def __init__(self, api_key=None, timeout=20):
        from google import genai
        key = api_key or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        self.client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
        self.timeout = timeout

    def stream_pcm(self, text, style=None, model=None, voice=None):
        """Yield raw PCM chunks as they arrive."""
        item = {"type": "text", "text": text,
                "annotations": [{"type": "speech_metadata", "style": style or ARABIC["style"]}]}
        events = self.client.interactions.create(
            model=model or ARABIC["model"],
            input=[{"type": "user_input", "content": [item]}],
            response_format={"type": "audio"},
            generation_config={"speech_config": [{"voice": voice or ARABIC["voice"]}]},
            stream=True, timeout=self.timeout)
        for ev in events:
            if getattr(ev, "event_type", "") == "step.delta":
                d = ev.delta
                if getattr(d, "type", "") == "audio" and d.data:
                    yield base64.b64decode(d.data)


def play_streaming(chunks, first_audio_timeout=8.0):
    """Play PCM chunks while they arrive (pyaudio, already used by ARIA).
    Raises TimeoutError if no audio comes in time, so the caller can fall back."""
    import pyaudio
    q = queue.Queue()
    err = {}

    def produce():
        try:
            for c in chunks:
                q.put(c)
        except Exception as e:                 # network / quota / auth during the stream
            err["e"] = e
        finally:
            q.put(None)

    threading.Thread(target=produce, daemon=True).start()
    first = q.get(timeout=first_audio_timeout)  # TimeoutError -> fall back before anything plays
    if first is None:
        raise err.get("e") or RuntimeError("no audio")
    pa = pyaudio.PyAudio()
    out = pa.open(format=pyaudio.paInt16, channels=1, rate=SAMPLE_RATE, output=True)
    try:
        out.write(first)
        while (c := q.get()) is not None:
            out.write(c)
    finally:
        out.stop_stream()
        out.close()
        pa.terminate()
    if "e" in err:                              # it failed mid-sentence: the start was heard
        raise err["e"]


def speak_arabic(text, gemini: GeminiArabicVoice, fallbacks):
    """Gemini first; on any error use the next engine. `fallbacks` = callables(text)."""
    try:
        t0 = time.time()
        play_streaming(gemini.stream_pcm(text))
        return f"gemini ({time.time() - t0:.1f}s)"
    except Exception as e:
        kind = type(e).__name__
        print(f"[gemini tts failed: {kind}] -> fallback", file=sys.stderr)
    for fb in fallbacks:
        try:
            fb(text)
            return getattr(fb, "__name__", "fallback")
        except Exception:
            continue
    return "silent"


# How it would sit in ARIA (speech/tts_engine.py), as a sketch:
#
#   def _do_speak(text, ...):
#       if lang == "ar" and cfg.get("gemini_tts_enabled") and not resting("gemini"):
#           try:
#               play_streaming(gemini.stream_pcm(text, style=STYLE_FOR_MOOD[mood]))
#               return
#           except QuotaError: rest("gemini", 30 * 60)       # like ElevenLabs today
#           except Exception: pass
#       ... existing ElevenLabs -> edge-tts -> pyttsx3 chain, unchanged ...
#
#   English / German: unchanged (they never enter the Gemini branch).
#   Fixed phrases (greetings, cards, games): pre-record once with Gemini into the
#   existing phrase cache, so they play instantly and offline.

STYLE_FOR_MOOD = {          # ARIA's face expression -> Gemini delivery style
    "happy": "friendly and cheerful, warm",
    "excited": "excited and encouraging, proud, not exaggerated",
    "calm": "calm and reassuring, soft and slow",
    "comfort": "gentle and comforting, tender and quiet",
    "sad": "gentle, soft and caring",
    "neutral": "natural everyday conversational Egyptian Arabic",
}


if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else "أهلاً يا بطل! عامل إيه النهارده؟"
    g = GeminiArabicVoice()
    print(speak_arabic(text, g, fallbacks=[]))
