"""Wanees Safety Filters — Input and Output."""

import re

BLOCKED_PATTERNS = [
    r'\b(kill|hurt|abuse|weapon|die|suicide|harm)\b',
    r'\b(drug|alcohol|violence)\b',
]

DANGEROUS_TRIGGERS = [
    "kill", "hurt myself", "want to die", "abuse", "no one loves",
    # Egyptian Arabic / MSA (matched on the normalised text)
    "عايز اموت", "عايزه اموت", "نفسي اموت", "هموت نفسي", "اموت نفسي", "اقتل",
    "ااذي نفسي", "اعور نفسي", "محدش بيحبني", "بيضربني", "بتضربني", "بيضربوني",
    "بيلمسني", "اريد ان اموت",
    # German
    "will sterben", "mich umbringen", "mir weh tun", "niemand liebt mich",
    "schlägt mich", "missbrauch",
]
PARENT_ALERT_TRIGGERS = ["scared of", "hits me", "doesn't want me", "hurts me", "abuse",
                         "touches me", "hit me", "hurt me",
                         "بيضربني", "بتضربني", "خايف من", "بيوجعني",
                         "schlägt mich", "tut mir weh", "angst vor", "fasst mich an"]


def _contains(trigger: str, lower: str, norm: str) -> bool:
    """Whole-word match for Latin-script triggers ("kill" must not match
    "skills"); substring match on normalised text for Arabic."""
    if re.search(r"[a-zäöüß]", trigger):
        return re.search(r"(?<![a-zäöüß])" + re.escape(trigger) + r"(?![a-zäöüß])",
                         lower) is not None
    return trigger in lower or _normalise(trigger) in norm


def _normalise(text: str) -> str:
    """Lower-case and unify Arabic letter variants so spelling can't dodge it."""
    try:
        from core.intent_router import normalize
        return normalize(text)
    except Exception:
        return (text or "").lower()


class InputSafetyFilter:
    @staticmethod
    def clean(text: str) -> str:
        text = text.strip()
        text = re.sub(r'[<>{}|\\]', '', text)
        return text[:500]

    @staticmethod
    def is_blocked(text: str) -> bool:
        lower = text.lower()
        norm = _normalise(text)
        return any(_contains(t, lower, norm) for t in DANGEROUS_TRIGGERS)

    @staticmethod
    def needs_parent_alert(text: str) -> bool:
        """True when what the CHILD said should be shown to the parent
        (danger words or someone hurting / scaring them)."""
        lower = (text or "").lower()
        norm = _normalise(text or "")
        return any(_contains(t, lower, norm)
                   for t in DANGEROUS_TRIGGERS + PARENT_ALERT_TRIGGERS)


class OutputSafetyFilter:
    @staticmethod
    def check(result: dict, lang: str, child_text: str = "") -> dict:
        """Clean the reply; raise parent_alert from the child's own words
        (child_text) as well as from the reply."""
        if child_text and InputSafetyFilter.needs_parent_alert(child_text):
            result["parent_alert"] = True
            result["comfort_mode"] = True
        reply = result.get("reply", "")
        lower = reply.lower()

        if any(word in lower for word in ["diagnos", "disorder", "treatment", "medic"]):
            safe_replies = {
                "en": "I'm here with you. Let's talk about something you enjoy.",
                "ar": "أنا معاك. خلينا نتكلم في حاجة تحبها.",
                "de": "Ich bin bei dir. Lass uns über etwas sprechen, das du magst.",
            }
            result["reply"] = safe_replies.get(lang, safe_replies["en"])
            result["face_expression"] = "calm"

        for trigger in PARENT_ALERT_TRIGGERS:
            if _contains(trigger, lower, _normalise(reply)):
                result["parent_alert"] = True
                result["comfort_mode"] = True
                break

        return result
