"""The parent's end-of-day summary.

Collects everything logged for one day (conversations, moods, activities,
check-in answers, appointments and how they went), asks Claude to write a
detailed summary for the parent, and stores it. Without cloud AI (no key,
no internet, or the parent switched cloud AI off) a plain factual summary
is written from the same data instead, so a summary always exists.
"""
from collections import Counter

import database.db_manager as db
from core.child_questions import describe_for_prompt
from core.log import log as _log

_LANG_NAME = {"en": "English", "ar": "Egyptian Arabic", "de": "German"}


def _summary_lang(child_id, child):
    pref = db.get_robot_prefs(child_id).get("summary_language", "auto")
    return child.get("language", "en") if pref in ("auto", "", None) else pref


def collect(child_id, day):
    child = db.get_child(child_id) or {}
    act = db.get_day_activity(child_id, day)
    act["child"] = child
    act["details"] = db.get_child_details(child_id)
    try:
        act["stars"] = int(db.get_setting(f"tokens_{child_id}", 0) or 0)
    except Exception:
        act["stars"] = 0
    return act


def _transcript(act, limit=80):
    lines = []
    for c in act["chats"][-limit:]:
        t = (c.get("timestamp") or "")[11:16]
        if c.get("user_message"):
            lines.append(f"[{t}] Child: {c['user_message']}")
        if c.get("wanees_reply"):
            lines.append(f"[{t}] Wanees: {c['wanees_reply']}")
    return "\n".join(lines) or "(no conversations today)"


def _facts_block(act):
    moods = Counter(e["emotion"] for e in act["emotions"] if e.get("emotion"))
    mood_line = ", ".join(f"{m} ×{n}" for m, n in moods.most_common()) or "no mood readings"
    events = Counter(e["kind"] for e in act["events"])
    event_line = ", ".join(f"{k} ×{n}" for k, n in events.most_common()) or "none logged"
    checkins = "\n".join(
        f"  • {c['kind']} check-in — asked: {c['question']} — answer: {c.get('answer') or '(no answer)'}"
        for c in act["checkins"]) or "  • none"
    reminders = "\n".join(
        f"  • {r['due_at'][11:16]} {r['title']} — reminded: {'yes' if r.get('reminded_at') else 'no'}"
        f" — how it went (child's words): {r.get('outcome') or '(not asked / no answer)'}"
        for r in act["reminders"]) or "  • none"
    followups = "\n".join(f"  • {e['detail']}" for e in act["events"]
                          if e["kind"] == "followup") or ""
    return (f"Mood readings (camera + self-report): {mood_line}\n"
            f"Activities and events: {event_line}\n"
            f"Daily check-ins:\n{checkins}\n"
            f"Appointments and reminders:\n{reminders}\n"
            + (f"Follow-up answers:\n{followups}\n" if followups else "")
            + f"Reward stars total: {act['stars']}")


def _ai_summary(child_id, day, act, lang):
    from ai.multi_provider import _load_config
    from ai import claude_client
    cfg = _load_config()
    child = act["child"]
    name = child.get("name", "the child")
    system = (
        "You write the end-of-day report a parent reads about their autistic child, based on "
        "what a home companion robot (Wanees) recorded today. Be warm, honest and specific. "
        "Quote the child's own words where useful. Do not diagnose, do not give medical advice, "
        "and do not invent anything that is not in the data — if something was not recorded, "
        f"say so. Write in {_LANG_NAME.get(lang, 'English')}. Use these headings:\n"
        "1. Today at a glance (2–3 sentences)\n"
        "2. Mood through the day\n"
        f"3. What {name} talked about\n"
        f"4. {name}'s plans and how the day went (check-ins)\n"
        "5. Appointments and how they went\n"
        "6. Activities and things to praise\n"
        "7. Things to notice (possible stress, triggers seen)\n"
        "8. Ideas for tonight and tomorrow (2–4 concrete suggestions, "
        "including one question the parent could ask)")
    user = (f"Child: {name}, age {child.get('age', '?')}, communication: "
            f"{child.get('communication_level', '?')}\n"
            f"Parent's profile of the child:\n{describe_for_prompt(act['details'])}\n\n"
            f"DATA FOR {day}\n{_facts_block(act)}\n\n"
            f"Conversation transcript:\n{_transcript(act)}")

    text = None
    try:
        text = claude_client.complete(system, [{"role": "user", "content": user}], cfg,
                                      effort="medium", max_tokens=12000, timeout=180.0)
    except Exception as e:
        _log(f"summary: Claude failed ({e}); trying other providers")
    if not text:
        try:
            from ai.multi_provider import generate_text
            text = generate_text(user, system=system, max_tokens=2500) or None
        except Exception as e:
            _log(f"summary: other providers failed ({e})")
    return text


def _plain_summary(act, day):
    """Written without AI: the facts, clearly laid out."""
    name = act["child"].get("name", "your child")
    lines = [f"Daily summary for {name} — {day}", "",
             f"Conversations: {len([c for c in act['chats'] if c.get('user_message')])} things said to Wanees.",
             "", _facts_block(act), ""]
    said = [c["user_message"] for c in act["chats"] if c.get("user_message")][-8:]
    if said:
        lines.append(f"Some of {name}'s own words today:")
        lines += [f"  • {s}" for s in said]
    lines += ["", "(Written without AI — add a Claude key or turn cloud AI on in "
                  "Robot & privacy for a detailed written summary.)"]
    return "\n".join(lines)


def write_summary(child_id, day, force=False):
    """Create (or with force, rewrite) the summary for `day`. Returns the text."""
    if not force:
        existing = db.get_daily_summary(child_id, day)
        if existing:
            return existing["text"]
    act = collect(child_id, day)
    lang = _summary_lang(child_id, act["child"])
    text, source = None, "ai"
    if db.get_robot_prefs(child_id).get("cloud_ai_enabled", True):
        text = _ai_summary(child_id, day, act, lang)
    if not text:
        text, source = _plain_summary(act, day), "plain"
    db.save_daily_summary(child_id, day, text, source)
    _log(f"summary: wrote {source} summary for child {child_id} on {day}")
    return text
