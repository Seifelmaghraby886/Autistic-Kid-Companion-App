"""Safe, real connection test for every external provider.

    py -3.11 scripts/api_connection_test.py

Rules (from the QA brief):
  * no key value is ever printed or logged — only "set" / "missing";
  * only free, read-only calls (list models / one 2-character TTS line for
    Azure, which is inside the F0 free tier); no chat generation is made;
  * a provider without credentials is BLOCKED, never PASS;
  * restricted providers (terms forbid under-18 users) are reported as
    RESTRICTED and not called.
Statuses: PASS, FAIL, BLOCKED, RESTRICTED.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.secrets import merge_secrets  # noqa: E402
from core.provider_control import RESTRICTED_PROVIDERS  # noqa: E402


def _cfg():
    return merge_secrets(json.loads((ROOT / "config" / "app_config.json")
                                    .read_text(encoding="utf-8")))


def _get(url, headers, timeout=15):
    import requests
    t0 = time.time()
    r = requests.get(url, headers=headers, timeout=timeout)
    return r.status_code, time.time() - t0, r


def test_anthropic(cfg):
    key = (cfg.get("anthropic_api_key") or "").strip()
    if not key:
        return "BLOCKED", "ANTHROPIC_API_KEY not set"
    code, sec, r = _get("https://api.anthropic.com/v1/models",
                        {"x-api-key": key, "anthropic-version": "2023-06-01"})
    if code != 200:
        return "FAIL", f"HTTP {code}"
    ids = [m.get("id") for m in r.json().get("data", [])]
    want = cfg.get("anthropic_model") or "claude-haiku-5-5"
    return ("PASS" if want in ids else "FAIL",
            f"models list in {sec:.2f}s; {want} {'listed' if want in ids else 'NOT listed'}")


def test_groq(cfg):
    key = (cfg.get("groq_api_key") or "").strip()
    if not key:
        return "BLOCKED", "GROQ_API_KEY not set"
    code, sec, r = _get("https://api.groq.com/openai/v1/models",
                        {"Authorization": f"Bearer {key}"})
    if code != 200:
        return "FAIL", f"HTTP {code}"
    ids = {m.get("id") for m in r.json().get("data", [])}
    from ai.multi_provider import GROQ_CHAT_MODELS
    have = [m for m in GROQ_CHAT_MODELS if m in ids]
    return ("PASS" if have else "FAIL",
            f"models list in {sec:.2f}s; chat models available: {have}")


def test_openai(cfg):
    key = (cfg.get("openai_api_key") or "").strip()
    if not key:
        return "BLOCKED", "OPENAI_API_KEY not set"
    code, sec, _ = _get("https://api.openai.com/v1/models",
                        {"Authorization": f"Bearer {key}"})
    return ("PASS" if code == 200 else "FAIL", f"HTTP {code} in {sec:.2f}s")


def test_azure(cfg):
    from speech import azure_speech
    r = azure_speech.connection_test(cfg)
    return r["status"], r["detail"]


def test_egyptalk(cfg):
    from speech import egyptalk
    if not egyptalk.available(cfg):
        return "BLOCKED", egyptalk.status(cfg)
    return "PASS", "NeMo python and model file found (offline; load not timed here)"


def main():
    cfg = _cfg()
    rows = [
        ("Anthropic Claude (LLM)", test_anthropic),
        ("Groq (LLM fallback)", test_groq),
        ("OpenAI (LLM fallback)", test_openai),
        ("Azure AI Speech (STT+TTS)", test_azure),
        ("EgypTalk-ASR (offline STT)", test_egyptalk),
    ]
    print(f"{'Provider':32} {'Status':10} Detail")
    for name, fn in rows:
        try:
            status, detail = fn(cfg)
        except Exception as e:
            status, detail = "FAIL", f"{e.__class__.__name__}: {str(e)[:100]}"
        print(f"{name:32} {status:10} {detail}")
    for key, why in RESTRICTED_PROVIDERS.items():
        print(f"{key:32} {'RESTRICTED':10} not called: {why}")


if __name__ == "__main__":
    main()
