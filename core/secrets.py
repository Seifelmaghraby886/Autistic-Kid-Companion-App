"""API keys live in the git-ignored .env file, never in app_config.json.

app_config.json is committed to a public repository, so every config
loader passes its dict through merge_secrets() to fill in the keys, and
every config writer passes it through strip_secrets() first, which moves
any key typed into the UI into .env and blanks it in the JSON.

.env accepts either format, one key per line:
    gemini_api_key=AIza...
    "gemini_api_key": "AIza...",
"""
import os
import re
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

_LINE = re.compile(r'^\s*"?([A-Za-z0-9_]+)"?\s*[:=]\s*"?(.*?)"?\s*,?\s*$')


def _is_secret(key: str) -> bool:
    return key.endswith("_api_key")


def read_secrets() -> dict:
    secrets = {}
    try:
        text = ENV_PATH.read_text(encoding="utf-8")
    except Exception:
        return secrets
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _LINE.match(line)
        if m:
            key, value = m.group(1).lower(), m.group(2).strip()
            if _is_secret(key) and value:
                secrets[key] = value
    return secrets


# Environment variables that are read too (they win over nothing: a key
# already in .env or the config is kept). ANTHROPIC_API_KEY, GROQ_API_KEY,
# OPENAI_API_KEY ... map to anthropic_api_key, groq_api_key ... by name.
_ENV_ALIASES = {
    "AZURE_SPEECH_KEY": "azure_speech_api_key",
}


def _env_secrets() -> dict:
    found = {}
    for name, value in os.environ.items():
        value = (value or "").strip()
        if not value:
            continue
        key = _ENV_ALIASES.get(name.upper()) or name.lower()
        if _is_secret(key):
            found[key] = value
    return found


def merge_secrets(cfg: dict) -> dict:
    """Fill empty *_api_key fields in cfg from .env, then from environment
    variables (in place; returns cfg). Values are never printed or logged."""
    for source in (read_secrets(), _env_secrets()):
        for key, value in source.items():
            if not (cfg.get(key) or "").strip():
                cfg[key] = value
    region = (os.environ.get("AZURE_SPEECH_REGION") or "").strip()
    if region and not (cfg.get("azure_speech_region") or "").strip():
        cfg["azure_speech_region"] = region
    return cfg


def _write(secrets: dict):
    ENV_PATH.write_text(
        "".join(f"{k}={v}\n" for k, v in sorted(secrets.items())),
        encoding="utf-8",
    )


def strip_secrets(cfg: dict) -> dict:
    """Move non-empty keys from cfg into .env; return a copy safe to commit.

    An empty key in cfg never deletes anything from .env — a config loaded
    without its secrets must not wipe them on save. Use clear_secret().
    """
    clean = dict(cfg)
    secrets = read_secrets()
    from_env = _env_secrets()
    changed = False
    for key in [k for k in cfg if _is_secret(k)]:
        value = (cfg.get(key) or "").strip()
        if value and from_env.get(key) == value:
            clean[key] = ""          # came from an environment variable: no copy
            continue
        if value and secrets.get(key) != value:
            secrets[key] = value
            changed = True
        clean[key] = ""
    if changed:
        _write(secrets)
    return clean


def clear_secret(key: str):
    secrets = read_secrets()
    if secrets.pop(key, None) is not None:
        _write(secrets)
