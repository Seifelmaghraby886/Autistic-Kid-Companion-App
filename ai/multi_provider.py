"""
Wanees Multi-Provider AI Client
Supports Gemini, Groq, Anthropic, OpenAI — automatic fallback chain.
"""

import json
import time
import re
from pathlib import Path

import database.db_manager as db
from ai.prompt_builder import build_system_prompt
from ai.safety_filter import InputSafetyFilter, OutputSafetyFilter
from ai.response_parser import parse_wanees_response
from core.provider_control import enabled_in


CFG_PATH = Path(__file__).parent.parent / "config" / "app_config.json"


def _load_config():
    try:
        with open(CFG_PATH, encoding="utf-8") as f:
            from core.secrets import merge_secrets
            return merge_secrets(json.load(f))
    except Exception:
        return {}


OFFLINE_RESPONSES = {
    "en": {"reply": "I'm here with you. Let's do something calm together.",
           "face_expression": "calm", "tts_style": "soft",
           "suggested_activity": "breathing", "comfort_mode": False,
           "parent_alert": False, "memory_update": "", "reason": "offline"},
    "ar": {"reply": "أنا معاك. خلينا نعمل حاجة هادية سوا.",
           "face_expression": "calm", "tts_style": "very_slow",
           "suggested_activity": "breathing", "comfort_mode": False,
           "parent_alert": False, "memory_update": "", "reason": "offline"},
    "de": {"reply": "Ich bin bei dir. Lass uns etwas Ruhiges machen.",
           "face_expression": "calm", "tts_style": "soft",
           "suggested_activity": "breathing", "comfort_mode": False,
           "parent_alert": False, "memory_update": "", "reason": "offline"},
}


_NO_REPEAT_NOTE = {
    "ar": "ملاحظة لونيس: ردك اللي فات كرر كلام قلته قبل كده. رد على آخر كلام الطفل بس، بكلام جديد",
    "en": "Note to Wanees: your reply repeated things you said before. Answer only the child's "
          "newest message, with new words",
    "de": "Hinweis für Wanees: Antworte nur auf die neueste Nachricht, mit neuen Worten",
}
_SENT_RE = re.compile(r"(?<=[.!?؟。])\s+")


def _norm_sentence(x: str) -> str:
    x = re.sub(r"[ً-ْـ]", "", x or "")          # Arabic diacritics
    x = re.sub(r"[^\w\s]", " ", x).lower()
    return " ".join(x.split())


def drop_repeats(reply: str, history) -> tuple:
    """Remove sentences Wanees already said in his last few replies.
    Returns (new_reply, anything_dropped)."""
    import difflib
    said = [m.get("content", "") for m in (history or [])[-8:] if m.get("role") == "assistant"]
    old = [_norm_sentence(x) for p in said for x in _SENT_RE.split(p) if _norm_sentence(x)]
    kept, dropped = [], False
    for sent in _SENT_RE.split((reply or "").strip()):
        n = _norm_sentence(sent)
        if n and len(n) > 6 and any(n == o or difflib.SequenceMatcher(None, n, o).ratio() > 0.82
                                    for o in old):
            dropped = True
            continue
        kept.append(sent)
    return " ".join(kept).strip(), dropped


def _has_question_or_content(text: str) -> bool:
    t = (text or "").strip()
    return bool(t) and ("?" in t or "؟" in t or len(_norm_sentence(t)) > 25)


def get_wanees_response(user_message, child_id, current_emotion="neutral",
                     current_mode="home", current_activity="none",
                     chat_history=None):
    """Main entry: routes to active provider, falls back through chain."""
    child = db.get_child(child_id) or {}
    prefs = db.get_child_preferences(child_id)
    memory = db.get_ai_memory(child_id)
    lang = child.get("language", "en")

    # Safety
    safe_msg = InputSafetyFilter.clean(user_message)
    if InputSafetyFilter.is_blocked(safe_msg):
        return _safety_response(lang)

    # Parent switch: with cloud AI off nothing the child says leaves the robot.
    if not db.get_robot_prefs(child_id).get("cloud_ai_enabled", True):
        from ai.local_companion import reply as local_reply
        return OutputSafetyFilter.check(local_reply(safe_msg, child), lang)

    cfg = _load_config()
    provider = cfg.get("ai_provider", "gemini").lower()
    system_prompt = build_system_prompt(child, prefs, memory,
                                        current_emotion, current_mode, current_activity)

    # Cache check first (avoids API call entirely for common phrases)
    # Only for the very first line of a conversation: once there is history a
    # cached reply would ignore the context, and it is kept per child so one
    # child's personalised answer is never replayed to another.
    cache_key = f"{child_id}:{safe_msg}"
    cached = None if chat_history else _check_response_cache(cache_key, lang)
    if cached:
        return cached

    # Provider chain — try active first, then fall back through free providers
    chain_priority = {
        "gemini":    [_call_gemini,    _call_groq,     _call_cerebras, _call_openrouter, _call_anthropic, _call_openai, _call_ollama],
        "groq":      [_call_groq,      _call_cerebras, _call_gemini,   _call_openrouter, _call_anthropic, _call_openai, _call_ollama],
        "cerebras":  [_call_cerebras,  _call_groq,     _call_gemini,   _call_openrouter, _call_anthropic, _call_openai, _call_ollama],
        "openrouter":[_call_openrouter,_call_groq,     _call_cerebras, _call_gemini,     _call_anthropic, _call_openai, _call_ollama],
        "anthropic": [_call_anthropic, _call_groq,     _call_cerebras, _call_gemini,     _call_openrouter, _call_openai, _call_ollama],
        "openai":    [_call_openai,    _call_groq,     _call_cerebras, _call_gemini,     _call_openrouter, _call_anthropic, _call_ollama],
        "ollama":    [_call_ollama,    _call_groq,     _call_cerebras, _call_gemini,     _call_openrouter, _call_anthropic, _call_openai],
    }
    chain = chain_priority.get(provider, chain_priority["groq"])

    last_error = None
    for fn in chain:
        if _provider_is_down(fn.__name__):
            continue
        try:
            _t0 = time.time()
            result = fn(safe_msg, system_prompt, cfg, lang, chat_history)
            if result and chat_history:
                # never say again what was already said: drop repeated
                # sentences; if nothing new is left, ask once more
                fresh, dropped = drop_repeats(result.get("reply", ""), chat_history)
                if dropped and not _has_question_or_content(fresh):
                    note = _NO_REPEAT_NOTE.get(lang, _NO_REPEAT_NOTE["en"])
                    retry = fn(f"{safe_msg}\n\n({note})",
                               system_prompt, cfg, lang, chat_history)
                    if retry and retry.get("reply"):
                        result = retry
                        fresh, dropped = drop_repeats(result["reply"], chat_history)
                if dropped and _has_question_or_content(fresh):
                    result["reply"] = fresh
            if result:
                try:
                    from core.log import log as _log
                    _log(f"AI: {fn.__name__.replace('_call_', '')} answered in {time.time() - _t0:.1f}s")
                except Exception:
                    pass
                result = OutputSafetyFilter.check(result, lang)
                # Polish to Egyptian if Arabic
                if lang == "ar":
                    try:
                        from ai.egyptian_polish import polish_to_egyptian
                        result["reply"] = polish_to_egyptian(result.get("reply", ""))
                    except Exception:
                        pass
                # Emotion tags ("[gasps]") are for the voice only: the
                # screen, history and logs get the clean text.
                from core.audio_tags import strip_audio_tags
                result["reply_spoken"] = result.get("reply", "")
                result["reply"] = strip_audio_tags(result["reply_spoken"])
                _remember_fact(child_id, result)
                if not chat_history:
                    cache_response(cache_key, lang, result)
                return result
        except RateLimitError as e:
            last_error = e
            _mark_provider_down(fn.__name__, 60)
            print(f"[{fn.__name__} rate-limited, falling back...]")
            continue
        except Exception as e:
            last_error = e
            # A bad key / retired model will not fix itself in the next few
            # minutes; a network blip might. Either way the child must not
            # wait for the same dead provider on every sentence.
            msg = str(e).lower()
            auth = any(s in msg for s in ("401", "402", "403", "payment required",
                                          "invalid api key", "leaked",
                                          "unauthorized", "permission"))
            _mark_provider_down(fn.__name__, 900 if auth else 45)
            print(f"[{fn.__name__} failed: {str(e)[:160]}]")
            continue

    # Save successful results to cache later (we add this when we have a result)

    # Everything failed — informative offline
    if last_error and "quota" in str(last_error).lower():
        msgs = {
            "en": "All AIs are taking a quick break. Try again in 30 seconds. 💙",
            "ar": "كل الذكاءات الاصطناعية بتاخد راحة. حاول تاني بعد 30 ثانية. 💙",
            "de": "Alle KIs machen eine Pause. Versuche es in 30 Sekunden. 💙",
        }
        fb = OFFLINE_RESPONSES.get(lang, OFFLINE_RESPONSES["en"]).copy()
        fb["reply"] = msgs.get(lang, msgs["en"])
        return fb

    # No provider reachable — answer locally instead of repeating one line.
    try:
        from ai.local_companion import reply as local_reply
        return OutputSafetyFilter.check(local_reply(safe_msg, child), lang)
    except Exception:
        return OFFLINE_RESPONSES.get(lang, OFFLINE_RESPONSES["en"])


def _remember_fact(child_id, result):
    """Keep the lasting fact a reply reported, if the parent allows memory.

    Nothing is kept from a reply that raised a parent alert: what a child
    says in distress goes to the parent, not into the robot's notes.
    """
    fact = (result.get("remember") or "").strip()
    result["remember"] = ""              # never replayed from the reply cache
    if not fact or result.get("parent_alert"):
        return
    try:
        if not db.get_robot_prefs(child_id).get("remember_conversations", True):
            return
        if InputSafetyFilter.is_blocked(fact):
            return
        db.add_child_fact(child_id, fact, source="wanees")
    except Exception as e:
        print(f"[memory: could not store fact: {e}]")


# ─── Circuit breaker ────────────────────────────────────────────────────
_provider_down_until = {}


def _provider_is_down(name: str) -> bool:
    import time
    return _provider_down_until.get(name, 0) > time.time()


def _mark_provider_down(name: str, seconds: float):
    import time
    _provider_down_until[name] = time.time() + seconds


def reset_provider_breakers():
    """Called when a parent edits keys / switches so providers are retried."""
    _provider_down_until.clear()


def provider_health() -> dict:
    """name -> seconds until it is tried again (0 = healthy)."""
    import time
    now = time.time()
    return {k: max(0, int(v - now)) for k, v in _provider_down_until.items()}


class RateLimitError(Exception):
    pass


# ─── Gemini (with multi-key rotation) ──────────────────────────────────
def _call_gemini(user_msg, system_prompt, cfg, lang, chat_history=None):
    if not enabled_in(cfg, "ai_gemini"):
        return None
    api_key = _get_rotating_gemini_key(cfg)
    if not api_key:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name=cfg.get("gemini_model", "gemini-2.5-flash"),
            system_instruction=system_prompt,
        )

        # Build history for Gemini
        if chat_history:
            history = []
            for h in chat_history:
                role = "user" if h["role"] == "user" else "model"
                history.append({"role": role, "parts": [h["content"]]})
            chat = model.start_chat(history=history)
        else:
            chat = None
        try:
            gc = genai.types.GenerationConfig(
                temperature=0.7, max_output_tokens=1024,
                response_mime_type="application/json",
            )
        except TypeError:
            gc = genai.types.GenerationConfig(temperature=0.7, max_output_tokens=1024)
        if chat:
            r = chat.send_message(user_msg, generation_config=gc)
        else:
            r = model.generate_content(user_msg, generation_config=gc)
        return parse_wanees_response(r.text.strip())
    except Exception as e:
        if "quota" in str(e).lower() or "429" in str(e) or "rate" in str(e).lower():
            raise RateLimitError(str(e))
        raise


# ─── Groq (Llama-3.3-70B) — FREE, FAST ─────────────────────────────────
# Free Groq models, each with its own per-minute allowance. When one is busy
# the next one answers just as fast, before slower providers are tried.
GROQ_CHAT_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
_groq_busy = {}           # model -> time it may be used again


def _call_groq(user_msg, system_prompt, cfg, lang, chat_history=None):
    if not enabled_in(cfg, "ai_groq"):
        return None
    api_key = cfg.get("groq_api_key", "").strip()
    if not api_key:
        return None
    from groq import Groq
    # no silent waiting: a busy model is skipped at once for the next one
    client = Groq(api_key=api_key, max_retries=0, timeout=12.0)
    msgs = [{"role": "system", "content": system_prompt}]
    if chat_history:
        msgs.extend(chat_history)
    msgs.append({"role": "user", "content": user_msg})
    first = cfg.get("groq_model", GROQ_CHAT_MODELS[0])
    models = [first] + [m for m in cfg.get("groq_fallback_models", GROQ_CHAT_MODELS) if m != first]
    last = None
    for model in models:
        if _groq_busy.get(model, 0) > time.time():
            continue
        try:
            response = _groq_create(client, dict(cfg, groq_model=model), messages=msgs,
                                    temperature=0.7, max_tokens=700,
                                    response_format={"type": "json_object"})
            return parse_wanees_response(response.choices[0].message.content.strip())
        except Exception as e:
            low = str(e).lower()
            if "rate" in low or "quota" in low or "429" in low:
                _groq_busy[model] = time.time() + 60
                last = e
                continue
            if any(x in low for x in ("json_validate_failed", "model_not_found", "decommissioned",
                                      "does not exist", "timed out", "timeout")):
                # this model can't answer right now: the next one will
                _groq_busy[model] = time.time() + (600 if "not" in low else 20)
                last = e
                continue
            raise
    raise RateLimitError(str(last or "all Groq models busy"))


_groq_model = {}          # discovered replacement for a retired model name
_GROQ_NOT_CHAT = ("whisper", "guard", "orpheus", "tts", "safeguard")
_GROQ_PREFERRED = ("gpt-oss-120b", "llama-3.3-70b", "qwen", "gpt-oss-20b", "llama")


def _groq_create(client, cfg, **kwargs):
    """Chat completion on Groq that survives a retired model name.

    Groq removes models a few times a year. When the configured one is gone
    the account is asked which chat models it has, and the best match is
    used for the rest of the run instead of failing every sentence.
    """
    model = cfg.get("groq_model", "openai/gpt-oss-120b")
    if _groq_model.get("gone") == model:
        model = _groq_model["id"]
    if "gpt-oss" in model and "reasoning_effort" not in kwargs:
        # a chat reply needs little thinking; "low" answers several times faster
        kwargs["reasoning_effort"] = cfg.get("groq_reasoning_effort", "low")
    try:
        return client.chat.completions.create(model=model, **kwargs)
    except Exception as e:
        msg = str(e).lower()
        if "model_not_found" not in msg and "decommissioned" not in msg                 and "does not exist" not in msg:
            raise
        ids = [m.id for m in client.models.list().data
               if not any(x in m.id.lower() for x in _GROQ_NOT_CHAT)]
        ids = [i for i in ids if i != model]
        if not ids:
            raise
        pick = next((i for want in _GROQ_PREFERRED for i in ids if want in i.lower()),
                    ids[0])
        _groq_model["id"], _groq_model["gone"] = pick, model
        print(f"[groq: model {model!r} is gone — using {pick!r}]")
        return client.chat.completions.create(model=pick, **kwargs)


# ─── Anthropic Claude ──────────────────────────────────────────────────
def _call_anthropic(user_msg, system_prompt, cfg, lang, chat_history=None):
    from ai import claude_client
    if not claude_client.available(cfg):
        return None
    msgs = list(chat_history) if chat_history else []
    # The API needs the conversation to open with the child; a check-in or
    # reminder starts with Wanees speaking first.
    if msgs and msgs[0]["role"] == "assistant":
        msgs.insert(0, {"role": "user", "content": "(the child comes over to Wanees)"})
    msgs.append({"role": "user", "content": user_msg})
    try:
        text = claude_client.complete(
            system_prompt + "\n\nIMPORTANT: Output ONLY the JSON object, nothing else.",
            msgs, cfg, effort="low", max_tokens=2048)
    except claude_client.ClaudeRateLimited as e:
        raise RateLimitError(str(e))
    return parse_wanees_response(text) if text else None


# ─── OpenAI GPT ───────────────────────────────────────────────────────
def _call_openai(user_msg, system_prompt, cfg, lang, chat_history=None):
    if not enabled_in(cfg, "ai_openai"):
        return None
    api_key = cfg.get("openai_api_key", "").strip()
    if not api_key:
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        msgs = [{"role": "system", "content": system_prompt}]
        if chat_history:
            msgs.extend(chat_history)
        msgs.append({"role": "user", "content": user_msg})
        response = client.chat.completions.create(
            model=cfg.get("openai_model", "gpt-4o-mini"),
            messages=msgs,
            temperature=0.7,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
        return parse_wanees_response(response.choices[0].message.content.strip())
    except Exception as e:
        if "rate" in str(e).lower() or "429" in str(e):
            raise RateLimitError(str(e))
        raise


# ─── Cerebras (FREE — 8,000 req/day) ──────────────────────────────────
def _call_cerebras(user_msg, system_prompt, cfg, lang, chat_history=None):
    if not enabled_in(cfg, "ai_cerebras"):
        return None
    api_key = cfg.get("cerebras_api_key", "").strip()
    if not api_key:
        return None
    try:
        import requests
        msgs = [{"role": "system", "content": system_prompt}]
        if chat_history:
            msgs.extend(chat_history)
        msgs.append({"role": "user", "content": user_msg})
        headers = {"Authorization": f"Bearer {api_key}",
                   "Content-Type": "application/json"}

        def _post(model):
            return requests.post(
                "https://api.cerebras.ai/v1/chat/completions", headers=headers,
                json={"model": model, "messages": msgs, "temperature": 0.7,
                      "max_tokens": 1024,
                      "response_format": {"type": "json_object"}},
                timeout=20)

        model = _cerebras_model.get("id") or cfg.get("cerebras_model", "gpt-oss-120b")
        response = _post(model)
        if response.status_code == 404:
            # The configured model was retired. Ask the account which models
            # exist and use the first one from now on.
            listing = requests.get("https://api.cerebras.ai/v1/models",
                                   headers=headers, timeout=10)
            ids = [m.get("id") for m in listing.json().get("data", [])] if listing.ok else []
            if ids:
                _cerebras_model["id"] = ids[0]
                print(f"[cerebras: model {model!r} is gone — using {ids[0]!r}]")
                response = _post(ids[0])
        if response.status_code == 429:
            raise RateLimitError("Cerebras rate limit")
        response.raise_for_status()
        data = response.json()
        text = data["choices"][0]["message"]["content"]
        return parse_wanees_response(text)
    except RateLimitError:
        raise
    except Exception as e:
        if "rate" in str(e).lower() or "429" in str(e) or "quota" in str(e).lower():
            raise RateLimitError(str(e))
        raise


_cerebras_model = {}      # discovered replacement for a retired model name


# ─── OpenRouter (free models available) ────────────────────────────────
def _call_openrouter(user_msg, system_prompt, cfg, lang, chat_history=None):
    if not enabled_in(cfg, "ai_openrouter"):
        return None
    api_key = cfg.get("openrouter_api_key", "").strip()
    if not api_key:
        return None
    try:
        import requests
        model = cfg.get("openrouter_model", "meta-llama/llama-3.3-70b-instruct:free")
        msgs = [{"role": "system", "content": system_prompt}]
        if chat_history:
            msgs.extend(chat_history)
        msgs.append({"role": "user", "content": user_msg})
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://wanees-companion.local",
                "X-Title": "Wanees Autism Companion",
            },
            json={
                "model": model,
                "messages": msgs,
                "temperature": 0.7,
                "max_tokens": 1024,
            },
            timeout=30,
        )
        if response.status_code == 429:
            raise RateLimitError("OpenRouter rate limit")
        response.raise_for_status()
        data = response.json()
        text = data["choices"][0]["message"]["content"]
        return parse_wanees_response(text)
    except RateLimitError:
        raise
    except Exception as e:
        if "rate" in str(e).lower() or "429" in str(e):
            raise RateLimitError(str(e))
        raise


# ─── Ollama (LOCAL — INFINITE, FREE, OFFLINE) ──────────────────────────
def _call_ollama(user_msg, system_prompt, cfg, lang, chat_history=None):
    """Calls local Ollama server. User must run `ollama serve` and pull a model."""
    if not enabled_in(cfg, "ai_ollama"):
        return None
    enabled = cfg.get("ollama_enabled", False)
    if not enabled:
        return None
    try:
        import requests
        url = cfg.get("ollama_url", "http://localhost:11434")
        model = cfg.get("ollama_model", "llama3.2:3b")
        msgs = [{"role": "system", "content": system_prompt}]
        if chat_history:
            msgs.extend(chat_history)
        msgs.append({"role": "user", "content": user_msg})
        response = requests.post(
            f"{url}/api/chat",
            json={
                "model": model,
                "messages": msgs,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.7, "num_predict": 1024},
            },
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()
        text = data["message"]["content"]
        return parse_wanees_response(text)
    except Exception as e:
        if "rate" in str(e).lower():
            raise RateLimitError(str(e))
        raise


# ─── Multi-key rotation for Gemini ─────────────────────────────────────
_gemini_key_index = 0


def _get_rotating_gemini_key(cfg):
    """Rotate through multiple Gemini keys to multiply free quota."""
    global _gemini_key_index
    keys = []
    primary = cfg.get("gemini_api_key", "").strip()
    if primary:
        keys.append(primary)
    extras = cfg.get("gemini_extra_keys", [])
    if isinstance(extras, list):
        keys.extend(k.strip() for k in extras if k.strip())
    if not keys:
        return ""
    key = keys[_gemini_key_index % len(keys)]
    _gemini_key_index += 1
    return key


# ─── Response cache (for common phrases) ───────────────────────────────
_response_cache = {}
_CACHE_MAX = 100


def _check_response_cache(message, lang):
    """Return cached response for common greetings/casual phrases."""
    prefix, _, message = message.rpartition(":")
    msg_lower = message.lower().strip()
    # Only cache ultra-common phrases (don't cache personal stuff)
    cacheable = {
        "hi": "greeting", "hello": "greeting", "hey": "greeting",
        "أهلا": "greeting", "اهلا": "greeting", "السلام عليكم": "greeting",
        "hallo": "greeting", "guten tag": "greeting",
        "thank you": "thanks", "thanks": "thanks", "شكرا": "thanks", "danke": "thanks",
        "goodbye": "goodbye", "bye": "goodbye", "مع السلامة": "goodbye", "tschüss": "goodbye",
    }
    cat = cacheable.get(msg_lower)
    if cat and (prefix, msg_lower, lang) in _response_cache:
        return _response_cache[(prefix, msg_lower, lang)]
    return None


def cache_response(message, lang, response):
    """Save common response to memory cache."""
    prefix, _, message = message.rpartition(":")
    msg_lower = message.lower().strip()
    cacheable_keys = {
        "hi", "hello", "hey", "أهلا", "اهلا", "السلام عليكم",
        "hallo", "guten tag", "thank you", "thanks", "شكرا", "danke",
        "goodbye", "bye", "مع السلامة", "tschüss",
    }
    if msg_lower in cacheable_keys and len(_response_cache) < _CACHE_MAX:
        _response_cache[(prefix, msg_lower, lang)] = response


def generate_text(prompt: str, system: str = "", json_mode: bool = False,
                  max_tokens: int = 1024) -> str:
    """Generic AI text generation with provider fallback. Used by all features."""
    cfg = _load_config()
    provider = cfg.get("ai_provider", "groq").lower()

    chain = ["groq", "cerebras", "gemini", "openrouter", "anthropic", "openai"]
    if provider in chain:
        chain.remove(provider)
        chain.insert(0, provider)

    for prov in chain:
        try:
            if prov == "anthropic":
                from ai import claude_client
                if claude_client.available(cfg):
                    sys_text = system or "You are a helpful assistant."
                    if json_mode:
                        sys_text += "\n\nReply with ONLY a JSON object, nothing else."
                    try:
                        # max_tokens covers Claude's thinking as well as the reply
                        text = claude_client.complete(
                            sys_text, [{"role": "user", "content": prompt}], cfg,
                            effort="low", max_tokens=max(2048, max_tokens * 2))
                    except claude_client.ClaudeRateLimited as e:
                        raise RateLimitError(str(e))
                    if text:
                        return text
                continue

            if prov == "groq" and cfg.get("groq_api_key") and enabled_in(cfg, "ai_groq"):
                from groq import Groq
                client = Groq(api_key=cfg["groq_api_key"])
                kwargs = {
                    "messages": [
                        {"role": "system", "content": system or "You are a helpful assistant."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.7,
                    "max_tokens": max_tokens,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                resp = _groq_create(client, cfg, **kwargs)
                return resp.choices[0].message.content.strip()

            if prov == "cerebras" and cfg.get("cerebras_api_key") and enabled_in(cfg, "ai_cerebras"):
                import requests
                payload = {
                    "model": cfg.get("cerebras_model", "gpt-oss-120b"),
                    "messages": [
                        {"role": "system", "content": system or "You are a helpful assistant."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.7, "max_tokens": max_tokens,
                }
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}
                r = requests.post(
                    "https://api.cerebras.ai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {cfg['cerebras_api_key']}"},
                    json=payload, timeout=30
                )
                if r.status_code == 429:
                    raise RateLimitError("Cerebras")
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"].strip()

            if prov == "gemini" and cfg.get("gemini_api_key") and enabled_in(cfg, "ai_gemini"):
                import google.generativeai as genai
                genai.configure(api_key=_get_rotating_gemini_key(cfg))
                model = genai.GenerativeModel(
                    cfg.get("gemini_model", "gemini-2.5-flash"),
                    system_instruction=system if system else None,
                )
                try:
                    gc = genai.types.GenerationConfig(
                        temperature=0.7, max_output_tokens=max_tokens,
                        response_mime_type="application/json" if json_mode else "text/plain",
                    )
                except TypeError:
                    gc = genai.types.GenerationConfig(temperature=0.7, max_output_tokens=max_tokens)
                resp = model.generate_content(prompt, generation_config=gc)
                return resp.text.strip()

            if prov == "openrouter" and cfg.get("openrouter_api_key") and enabled_in(cfg, "ai_openrouter"):
                import requests
                r = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {cfg['openrouter_api_key']}",
                        "HTTP-Referer": "https://wanees.local",
                    },
                    json={
                        "model": cfg.get("openrouter_model", "meta-llama/llama-3.3-70b-instruct:free"),
                        "messages": [
                            {"role": "system", "content": system or "You are a helpful assistant."},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.7, "max_tokens": max_tokens,
                    }, timeout=30
                )
                if r.status_code == 429:
                    raise RateLimitError("OpenRouter")
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"].strip()

        except RateLimitError:
            print(f"[{prov} rate limit, trying next...]")
            continue
        except Exception as e:
            print(f"[{prov} failed: {e}]")
            continue

    return ""  # All providers failed


def generate_vision(image_bytes: bytes, prompt: str, json_mode: bool = True) -> str:
    """Vision-language model call. Tries Groq Llama-Vision → Gemini Vision."""
    import base64
    cfg = _load_config()
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

    # Try Groq vision first (free)
    try:
        if cfg.get("groq_api_key") and enabled_in(cfg, "ai_groq"):
            from groq import Groq
            client = Groq(api_key=cfg["groq_api_key"])
            # Try current Groq vision models in order of preference
            models_to_try = [
                "meta-llama/llama-4-scout-17b-16e-instruct",
                "meta-llama/llama-4-maverick-17b-128e-instruct",
                "llama-3.2-11b-vision-preview",
            ]
            for model_name in models_to_try:
                try:
                    kwargs = {
                        "model": model_name,
                        "messages": [
                            {"role": "user", "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_b64}"
                                }},
                            ]},
                        ],
                        "temperature": 0.3, "max_tokens": 600,
                    }
                    if json_mode:
                        kwargs["response_format"] = {"type": "json_object"}
                    resp = client.chat.completions.create(**kwargs)
                    return resp.choices[0].message.content.strip()
                except Exception as e:
                    if "decommissioned" in str(e) or "not_found" in str(e).lower():
                        continue
                    raise
    except Exception as e:
        print(f"[Groq vision failed: {e}]")

    # Try Gemini vision (also free)
    try:
        if cfg.get("gemini_api_key") and enabled_in(cfg, "ai_gemini"):
            import google.generativeai as genai
            genai.configure(api_key=cfg["gemini_api_key"])
            model = genai.GenerativeModel(cfg.get("gemini_model", "gemini-2.5-flash"))
            try:
                gc = genai.types.GenerationConfig(
                    temperature=0.3, max_output_tokens=600,
                    response_mime_type="application/json" if json_mode else "text/plain",
                )
            except TypeError:
                gc = genai.types.GenerationConfig(temperature=0.3, max_output_tokens=600)
            resp = model.generate_content(
                [prompt, {"mime_type": "image/jpeg", "data": image_bytes}],
                generation_config=gc
            )
            return resp.text.strip()
    except Exception as e:
        print(f"[Gemini vision failed: {e}]")

    return ""


def _safety_response(lang):
    msgs = {
        "en": "I hear you. I'm here to keep you safe. Let's talk about something gentle.",
        "ar": "أنا سامعك. أنا هنا عشان أبقى معاك بأمان. خلينا نتكلم في حاجة هادية.",
        "de": "Ich höre dich. Ich bin hier, um dir zu helfen.",
    }
    return {
        "reply": msgs.get(lang, msgs["en"]),
        "face_expression": "calm", "tts_style": "soft",
        "suggested_activity": "breathing", "comfort_mode": True,
        "parent_alert": True, "memory_update": "", "reason": "safety_filter"
    }
