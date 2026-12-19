"""Anthropic Claude — Wanees's main AI.

One function, `complete()`, used by the live conversation, every
`generate_text()` feature (stories, coach, suggestions) and the parent's
daily summary. Returns None when Claude is switched off or has no key, so
callers fall through to the next provider.
"""
# the anthropic SDK takes ~6 s to import; it is loaded only when Claude is used

from core.provider_control import enabled_in

# Claude Haiku 5.5: fast, low-cost, good at following the child-safety rules.
# Sonnet 5.5 is the recommended choice for the parent's report (REPORT_MODEL).
DEFAULT_MODEL = "claude-haiku-5-5"
REPORT_MODEL = "claude-sonnet-5-5"

# Text that splits a system prompt into a stable, cacheable part (persona,
# rules, the parent's profile of the child) and a part that changes every
# turn (time, mood, today's plans). prompt_builder places it.
VOLATILE_MARKER = "\n\n### RIGHT NOW\n"


class ClaudeRateLimited(Exception):
    pass


def _model(cfg) -> str:
    model = (cfg.get("anthropic_model") or "").strip()
    # Models from older configs (claude-3-*) are retired.
    if not model or model.startswith("claude-3"):
        return DEFAULT_MODEL
    return model


def _system_blocks(system: str):
    if not system:
        return []
    stable, sep, volatile = system.partition(VOLATILE_MARKER)
    blocks = [{"type": "text", "text": stable,
               "cache_control": {"type": "ephemeral"}}]
    if sep and volatile.strip():
        blocks.append({"type": "text", "text": "RIGHT NOW\n" + volatile})
    return blocks


def available(cfg) -> bool:
    return bool((cfg.get("anthropic_api_key") or "").strip()) and enabled_in(cfg, "ai_anthropic")


def complete(system, messages, cfg, effort="low", max_tokens=2048, timeout=45.0):
    """Send a conversation to Claude and return the reply text.

    effort: "low" for live chat (fast replies), "medium"/"high" for the
    parent summary. Thinking is adaptive (on by default) and effort sets
    how much. Returns None if Claude is unavailable or declined to answer.
    """
    if not available(cfg):
        return None
    import anthropic
    client = anthropic.Anthropic(api_key=cfg["anthropic_api_key"].strip(),
                                 timeout=timeout, max_retries=1)
    model = _model(cfg)
    params = dict(
        model=model,
        max_tokens=max_tokens,
        system=_system_blocks(system),
        messages=messages,
        output_config={"effort": effort},
    )
    try:
        if model.startswith("claude-haiku"):
            # Claude Haiku 5.5 has no server-side refusal fallback: a refusal
            # is handled below (None -> next provider in the chain).
            response = client.messages.create(**params)
        else:
            # Opus / Sonnet: if a safety classifier declines, the API retries
            # on a fallback model inside the same call.
            response = client.beta.messages.create(
                **params, betas=["server-side-fallback-2026-07-01"],
                fallbacks="default")
    except anthropic.RateLimitError as e:
        raise ClaudeRateLimited(str(e))

    if response.stop_reason == "refusal":
        return None
    return "".join(b.text for b in response.content if b.type == "text").strip() or None
