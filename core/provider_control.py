"""
Wanees Provider Control
=====================
Central on/off control for every AI, TTS and STT provider. The Provider
Control Center screen flips these switches; the engines read them so a
parent or developer can choose exactly which services run at any moment.

State lives in config/app_config.json under "providers_enabled", so it
survives restarts and takes effect live — the engines re-read the config
on every request, so a toggle applies to the very next AI reply / spoken
line / transcription with no restart needed.
"""

import json
from pathlib import Path

_CFG_PATH = Path(__file__).parent.parent / "config" / "app_config.json"

# provider key -> default enabled.  Prefixes: ai_ / tts_ / stt_
DEFAULT_PROVIDERS = {
    # AI brain — tried top-to-bottom; first enabled + reachable one wins
    "ai_groq":        True,
    "ai_cerebras":    True,
    "ai_gemini":      True,
    "ai_openrouter":  True,
    "ai_anthropic":   True,
    "ai_openai":      True,
    "ai_ollama":      False,
    # Azure AI Speech (recommended stack) — needs AZURE_SPEECH_KEY/REGION in .env
    "tts_azure":      True,
    "stt_azure":      True,
    # Wanees's voice (TTS)
    "tts_elevenlabs": True,
    "tts_edge":       True,
    "tts_pyttsx3":    True,
    # Listening (STT)
    "stt_elevenlabs": True,
    "stt_egyptalk":   True,
    "stt_whisper":    True,
    "stt_google":     True,
}


def _load() -> dict:
    try:
        from core.secrets import merge_secrets
        return merge_secrets(json.loads(_CFG_PATH.read_text(encoding="utf-8")))
    except Exception:
        return {}


def _save(cfg: dict) -> bool:
    try:
        from core.secrets import strip_secrets
        _CFG_PATH.write_text(
            json.dumps(strip_secrets(cfg), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return True
    except Exception:
        return False


# Providers whose terms do not allow a children's product, or that keep the
# data they receive (see reports/WANEES AI technology stack.md):
#   Gemini API (Google terms: no apps for under-18s), ElevenLabs (terms s.1(a):
#   no under-18 users), Cerebras / OpenRouter free routes (no zero-retention
#   guarantee), Google's free web speech endpoint (no data agreement).
# They stay in the code for the developer's own tests, but are never used with
# a child unless "dev_allow_restricted_providers" is true (all of them) or the
# provider is named in "allowed_restricted_providers" (one by one), e.g.
# ["tts_elevenlabs"]: only Wanees's own sentences (text) go to ElevenLabs.
RESTRICTED_PROVIDERS = {
    "ai_gemini":      "Gemini API terms forbid apps for under-18 users",
    "ai_cerebras":    "no zero-data-retention guarantee on the free tier",
    "ai_openrouter":  "free routes may log prompts; no zero-data-retention",
    "tts_elevenlabs": "ElevenLabs terms s.1(a) forbid under-18 users",
    "stt_elevenlabs": "ElevenLabs terms s.1(a) forbid under-18 users",
    "stt_google":     "unofficial Google web-speech endpoint, no data agreement",
}


def restricted_allowed(cfg: dict) -> bool:
    """True only when the developer explicitly allowed restricted providers."""
    return bool((cfg or {}).get("dev_allow_restricted_providers", False))


def enabled_in(cfg: dict, key: str) -> bool:
    """Check a provider against an already-loaded config dict (no file read).

    Restricted providers (RESTRICTED_PROVIDERS) count as off unless the
    developer set dev_allow_restricted_providers.
    """
    if (key in RESTRICTED_PROVIDERS and not restricted_allowed(cfg)
            and key not in ((cfg or {}).get("allowed_restricted_providers") or [])):
        return False
    table = (cfg or {}).get("providers_enabled", {})
    return bool(table.get(key, DEFAULT_PROVIDERS.get(key, True)))


def is_enabled(key: str) -> bool:
    """Check a provider, reading config from disk (when no cfg is at hand)."""
    return enabled_in(_load(), key)


def all_states() -> dict:
    """Return {key: bool} for every provider, with defaults filled in."""
    table = _load().get("providers_enabled", {})
    return {k: bool(table.get(k, d)) for k, d in DEFAULT_PROVIDERS.items()}


def set_enabled(key: str, value: bool) -> bool:
    """Flip one provider on/off and persist it. Returns True on success."""
    if key not in DEFAULT_PROVIDERS:
        return False
    cfg = _load()
    table = cfg.get("providers_enabled", {})
    for k, d in DEFAULT_PROVIDERS.items():   # keep the file self-documenting
        table.setdefault(k, d)
    table[key] = bool(value)
    cfg["providers_enabled"] = table
    return _save(cfg)


def set_api_key(cfg_key: str, value: str) -> bool:
    """Save (or clear) an API key in app_config.json. Returns True on success."""
    value = (value or "").strip()
    if not value:
        from core.secrets import clear_secret
        clear_secret(cfg_key)
    cfg = _load()
    cfg[cfg_key] = value
    return _save(cfg)


def set_config_value(key: str, value) -> bool:
    """Save one non-secret setting (e.g. elevenlabs_voice_id)."""
    cfg = _load()
    cfg[key] = value
    return _save(cfg)


def get_api_key(cfg_key: str) -> str:
    """Read an API key from app_config.json (empty string if unset)."""
    return str(_load().get(cfg_key, "") or "")
