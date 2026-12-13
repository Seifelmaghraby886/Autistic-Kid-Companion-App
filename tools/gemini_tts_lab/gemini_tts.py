"""
Gemini TTS core for the WANEES (ARIA) voice test lab.

Separate from the main app on purpose: nothing here is imported by ARIA.
Built on the official Google GenAI SDK (google-genai >= 2.25, tested with 3.9.0)
and the Interactions API that the Gemini 3.8 TTS models use
(https://ai.google.dev/gemini-api/docs/speech-generation):

  * the spoken words go in the `text` field (a verbatim transcript), and the
    delivery goes in a `speech_metadata` annotation (`style`), so style
    instructions are never read aloud;
  * output is 24 kHz mono 16-bit PCM (WAV when not streaming, raw L16 chunks
    when streaming);
  * the Extended Voice Library is listed with client.voices.list(...), and a
    custom voice can be designed with client.voices.create(type="prompted").

API key: read from the environment variable GEMINI_API_KEY (or GOOGLE_API_KEY).
For convenience the lab can also read it from a .env file (KEY=value lines)
— never from code. The key is never printed or written to logs.
"""
import base64
import io
import os
import re
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent
PROJECT_ENV = LAB_DIR.parent.parent / ".env"          # the ARIA project's git-ignored .env

# ── models (verified in the official docs, December 2026) ───────────────────
# USD per 1M tokens, Standard paid tier; audio is billed at 25 tokens/second.
MODELS = {
    "gemini-3.8-flash-tts": {
        "label": "Gemini 3.8 Flash TTS", "status": "stable (new)", "api": "interactions",
        "egyptian": True, "voice_library": True, "voice_design": True, "streaming": True,
        "price_in": 0.50, "price_out": 9.00, "free_tier": True,
        "note": "flagship; regional accents and dialects; prices double on 2027-01-01 ($1 / $18)",
    },
    "gemini-3.8-flash-lite-tts": {
        "label": "Gemini 3.8 Flash-Lite TTS", "status": "stable (new)", "api": "interactions",
        "egyptian": True, "voice_library": True, "voice_design": True, "streaming": True,
        "price_in": 0.50, "price_out": 6.00, "free_tier": True,
        "note": "fast, cheaper; replaces 3.1 preview; prices double on 2027-01-01 ($1 / $12)",
    },
    "gemini-3.1-flash-tts-preview": {
        "label": "Gemini 3.1 Flash TTS (legacy preview)", "status": "legacy preview", "api": "interactions",
        "egyptian": None, "voice_library": False, "voice_design": False, "streaming": True,
        "price_in": 1.00, "price_out": 20.00, "free_tier": True,
        "note": "docs recommend migrating to 3.8; returns raw L16 by default",
    },
    "gemini-2.5-flash-preview-tts": {
        "label": "Gemini 2.5 Flash TTS (preview)", "status": "preview", "api": "interactions",
        "egyptian": None, "voice_library": False, "voice_design": False, "streaming": True,
        "price_in": 0.50, "price_out": 10.00, "free_tier": True, "note": "",
    },
    "gemini-2.5-pro-preview-tts": {
        "label": "Gemini 2.5 Pro TTS (preview)", "status": "preview", "api": "interactions",
        "egyptian": None, "voice_library": False, "voice_design": False, "streaming": True,
        "price_in": 1.00, "price_out": 20.00, "free_tier": False,
        "note": "no free tier (billing required)",
    },
}

# The 30 prebuilt voices with the docs' one-word description. The docs do NOT
# give their gender: it is measured by listening / pitch, never assumed.
PREBUILT_VOICES = {
    "Zephyr": "Bright", "Puck": "Upbeat", "Charon": "Informative", "Kore": "Firm",
    "Fenrir": "Excitable", "Leda": "Youthful", "Orus": "Firm", "Aoede": "Breezy",
    "Callirrhoe": "Easy-going", "Autonoe": "Bright", "Enceladus": "Breathy", "Iapetus": "Clear",
    "Umbriel": "Easy-going", "Algieba": "Smooth", "Despina": "Smooth", "Erinome": "Clear",
    "Algenib": "Gravelly", "Rasalgethi": "Informative", "Laomedeia": "Upbeat", "Achernar": "Soft",
    "Alnilam": "Firm", "Schedar": "Even", "Gacrux": "Mature", "Pulcherrima": "Forward",
    "Achird": "Friendly", "Zubenelgenubi": "Casual", "Vindemiatrix": "Gentle",
    "Sadachbia": "Lively", "Sadaltager": "Knowledgeable", "Sulafat": "Warm",
}

AUDIO_TOKENS_PER_SECOND = 25
SAMPLE_RATE = 24000


# ── key handling ────────────────────────────────────────────────────────────
def _read_env_file(path: Path) -> dict:
    out = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*[=:]\s*\"?([^\"#]*)\"?", line)
            if m:
                out[m.group(1).upper()] = m.group(2).strip()
    except OSError:
        pass
    return out


def find_api_key():
    """(key, source). Environment first; then the lab's .env; then the ARIA project .env."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        if os.environ.get(name, "").strip():
            return os.environ[name].strip(), f"environment variable {name}"
    for path, label in ((LAB_DIR / ".env", "tools/gemini_tts_lab/.env"),
                        (PROJECT_ENV, "project .env")):
        env = _read_env_file(path)
        for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
            if env.get(name):
                return env[name], f"{label} ({name})"
    return None, "not configured"


def mask(text: str, key: str = None) -> str:
    """Remove the key (and anything key-shaped) from text before showing/logging it."""
    text = str(text)
    if key:
        text = text.replace(key, "***")
    return re.sub(r"AIza[0-9A-Za-z_\-]{20,}", "AIza***", text)


# ── errors ──────────────────────────────────────────────────────────────────
class TTSError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind            # auth | quota | not_found | bad_request | network | server | other


def classify(exc, key=None) -> TTSError:
    msg = mask(exc, key)
    low = msg.lower()
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (401, 403) or "api key not valid" in low or "permission" in low or "unauthenticated" in low:
        return TTSError("auth", f"Authentication failed: {msg}")
    if code == 429 or "resource_exhausted" in low or "quota" in low or "rate limit" in low:
        return TTSError("quota", f"Quota / rate limit: {msg}")
    if code == 404 or "not found" in low or "not_found" in low:
        return TTSError("not_found", f"Not available for this key: {msg}")
    if code == 400 or "invalid_argument" in low:
        return TTSError("bad_request", f"Rejected request: {msg}")
    if code and int(code) >= 500:
        return TTSError("server", f"Google server error: {msg}")
    if "timed out" in low or "connection" in low or "timeout" in low:
        return TTSError("network", f"Network problem: {msg}")
    return TTSError("other", msg)


# ── results ─────────────────────────────────────────────────────────────────
@dataclass
class TTSResult:
    model: str
    voice: str
    text: str
    style: str
    wav: bytes = b""
    ttfa: float = 0.0               # seconds until the first audio arrived
    total: float = 0.0              # seconds until all audio arrived
    duration: float = 0.0           # seconds of speech produced
    streamed: bool = False
    chunks: int = 0
    est_cost: float = 0.0           # USD, Standard tier
    usage: dict = field(default_factory=dict)


def estimate_cost(model: str, text: str, style: str, audio_seconds: float, usage=None) -> float:
    """USD on the Standard paid tier (free tier = $0). Uses the response's token
    usage when Google returns it; otherwise ~4 chars per input token."""
    m = MODELS.get(model, {})
    usage = usage or {}
    tin = usage.get("input_tokens") or max(1, (len(text) + len(style or "")) // 4)
    tout = usage.get("output_tokens") or audio_seconds * AUDIO_TOKENS_PER_SECOND
    return tin / 1e6 * m.get("price_in", 0) + tout / 1e6 * m.get("price_out", 0)


def pcm_to_wav(pcm: bytes, rate=SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def wav_seconds(wav: bytes) -> float:
    try:
        with wave.open(io.BytesIO(wav)) as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 0.0


def _usage(obj) -> dict:
    u = getattr(obj, "usage", None) or getattr(obj, "usage_metadata", None)
    if not u:
        return {}
    d = u if isinstance(u, dict) else (u.model_dump() if hasattr(u, "model_dump") else vars(u))
    out = {}
    for k, v in d.items():
        if isinstance(v, (int, float)):
            kk = k.lower()
            if "input" in kk or "prompt" in kk:
                out["input_tokens"] = out.get("input_tokens", 0) + v
            elif "output" in kk or "candidate" in kk:
                out["output_tokens"] = out.get("output_tokens", 0) + v
    return out


# ── client ──────────────────────────────────────────────────────────────────
class GeminiTTS:
    def __init__(self, api_key=None):
        from google import genai
        self.key, self.key_source = (api_key, "given") if api_key else find_api_key()
        if not self.key:
            raise TTSError("auth", "No API key. Set the environment variable GEMINI_API_KEY "
                                   "(see README.md).")
        # No silent SDK retries: a quota / rate-limit error must surface at once
        # (the lab reports it and decides whether to wait). Timeout in milliseconds.
        self.client = genai.Client(api_key=self.key, http_options={
            "api_version": "v1beta", "timeout": 60_000, "retry_options": {"attempts": 1}})

    # connection / availability
    def verify(self) -> dict:
        """List the account's models once: proves the key works and shows which TTS models it can use."""
        t0 = time.time()
        try:
            names = [m.name for m in self.client.models.list()]
        except Exception as e:
            raise classify(e, self.key)
        tts = sorted(n.split("/")[-1] for n in names if "tts" in n.lower())
        return {"ok": True, "seconds": round(time.time() - t0, 2), "models_total": len(names),
                "tts_models": tts}

    def model_available(self, model: str):
        try:
            m = self.client.models.get(model=model)
            return True, getattr(m, "display_name", "") or model
        except Exception as e:
            err = classify(e, self.key)
            return False, f"{err.kind}: {err}"

    # voices
    def list_voices(self, **filters) -> list:
        """Extended Voice Library (client.voices.list). Filters e.g. language_code=[...],
        gender=["female"], contexts=["Conversational"], search="warm"."""
        out, token = [], None
        fields = ("id", "display_name", "language_code", "region_code", "accent", "gender",
                  "pitch", "persona", "context", "description", "type")
        try:
            for _page in range(50):
                kw = dict(filters, page_size=filters.get("page_size", 100))
                if token:
                    kw["page_token"] = token
                resp = self.client.voices.list(**kw)
                for v in (getattr(resp, "voices", None) or []):
                    out.append({k: getattr(v, k, None) for k in fields})
                token = getattr(resp, "next_page_token", None)
                if not token:
                    break
        except Exception as e:
            raise classify(e, self.key)
        return out

    def design_voice(self, description: str, name: str, model="gemini-3.8-flash-tts",
                     language_code="ar-EG", gender="female"):
        """Voice design: a custom voice from a description. Returns (voice_id, preview_wav)."""
        try:
            v = self.client.voices.create(store=True, voice={
                "model": model, "type": "prompted", "display_name": name,
                "gender": gender, "language_code": language_code,
                "prompted": {"input": description}})
        except Exception as e:
            raise classify(e, self.key)
        sample = getattr(getattr(v, "sample_audio", None), "data", None)
        return v.id, (base64.b64decode(sample) if sample else b"")

    # speech
    def _request(self, model, voice, text, style):
        item = {"type": "text", "text": text}
        if style and style.strip():
            # delivery instructions travel as metadata, never inside the spoken text
            item["annotations"] = [{"type": "speech_metadata", "style": style.strip()}]
        return {"model": model,
                "input": [{"type": "user_input", "content": [item]}],
                "response_format": {"type": "audio"},
                "generation_config": {"speech_config": [{"voice": voice}]}}

    def synthesize(self, model, voice, text, style="", stream=False, timeout=90) -> TTSResult:
        res = TTSResult(model=model, voice=voice, text=text, style=style, streamed=stream)
        body = self._request(model, voice, text, style)
        t0 = time.time()
        try:
            if stream:
                pcm = bytearray()
                for ev in self.client.interactions.create(**body, stream=True):
                    if getattr(ev, "event_type", "") == "step.delta":
                        d = getattr(ev, "delta", None)
                        if d is not None and getattr(d, "type", "") == "audio" and getattr(d, "data", None):
                            if not pcm:
                                res.ttfa = time.time() - t0
                            pcm.extend(base64.b64decode(d.data))
                            res.chunks += 1
                    if not res.usage:
                        res.usage = _usage(ev)
                res.wav = pcm_to_wav(bytes(pcm))
            else:
                it = self.client.interactions.create(**body)
                raw = base64.b64decode(it.output_audio.data)
                res.wav = raw if raw[:4] == b"RIFF" else pcm_to_wav(raw)   # older models: raw L16
                res.ttfa = time.time() - t0
                res.usage = _usage(it)
        except TTSError:
            raise
        except Exception as e:
            raise classify(e, self.key)
        res.total = time.time() - t0
        res.duration = wav_seconds(res.wav)
        if not res.duration:
            raise TTSError("other", "The model returned no audio.")
        res.est_cost = estimate_cost(model, text, style, res.duration, res.usage)
        return res


def safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("_")[:60]


def save_sample(res: TTSResult, sample_id: str, style_id: str, root: Path = None) -> Path:
    """samples/<model>/<voice>/<sample_id>__<style_id>.wav"""
    root = root or (LAB_DIR / "samples")
    folder = root / safe_name(res.model) / safe_name(res.voice)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{safe_name(sample_id)}__{safe_name(style_id)}.wav"
    path.write_bytes(res.wav)
    return path
