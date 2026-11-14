"""
Wanees — AAC interpreter.

Turns "the child chose this card" into what the robot should do. It is pure
Python with no network, no AI model and no Qt: the same selection always gives
the same, safe answer, on Windows and on the Pi, online or offline. The cloud
AI is only ever layered on top (free conversation); it is never needed for a
child to be understood.

    result = interpret("sad", child, prefs)
    result.reply        -> what Wanees says
    result.expression   -> the face to show
    result.action       -> what the OS should do ("navigate:games", "quiet", …)
    result.followups    -> the next (max 3) choices to offer
"""

from dataclasses import dataclass, field

from aac import vocabulary as vocab

_NO_OFFER = {"en": "Okay. Not now.", "ar": "ماشي. مش دلوقتي."}
_YES_PLAIN = {"en": "Okay!", "ar": "تمام!"}
_HEARD = {"en": "I heard you: {label}.", "ar": "سمعتك: {label}."}
_OFFER = {
    "calm":   {"en": "Would you like to go to the calm zone?",
               "ar": "تحب نروح ركن الهدوء؟"},
    "games":  {"en": "Would you like to play a game?", "ar": "تحب نلعب لعبة؟"},
    "music":  {"en": "Would you like some calm music?", "ar": "تحب نسمع موسيقى هادية؟"},
    "schedule": {"en": "Shall we look at your day?", "ar": "نشوف يومك؟"},
    "story":  {"en": "Would you like a story?", "ar": "تحب حكاية؟"},
}


@dataclass
class AACResult:
    key: str
    said: str                     # the child's message (shown + logged)
    reply: str                    # what Wanees answers
    expression: str = "calm"
    tts_style: str = "soft"
    action: str = ""
    followups: list = field(default_factory=list)   # card keys
    feeling: str = ""
    essential: bool = False       # must be spoken even in quiet mode


class AACInterpreter:
    """Stateful only for the pending yes/no offer."""

    def __init__(self, lang: str = "en"):
        self.lang = lang if lang in ("en", "ar") else "en"
        self.pending_offer = ""        # destination waiting for a yes / no

    # ── offers (Wanees asks, the child answers with ✅ / ❌) ─────────
    def make_offer(self, dest: str) -> str:
        """Start a yes/no question. Returns the sentence Wanees should say."""
        line = _OFFER.get(dest)
        if not line:
            return ""
        self.pending_offer = dest
        return vocab.text(line, self.lang)

    def clear_offer(self):
        self.pending_offer = ""

    # ── selection ────────────────────────────────────────────────────
    def interpret(self, key: str, child: dict = None, custom: dict = None) -> AACResult:
        child = child or {}
        lang = self.lang

        if custom is not None:                       # a parent-made card
            label = custom.get("label", "")
            said = custom.get("speech") or label
            return AACResult(
                key=f"custom:{custom.get('card_id', '')}", said=said,
                reply=vocab.text(_HEARD, lang).format(label=label),
                expression="happy", essential=True)

        card = vocab.CARDS.get(key)
        if card is None:
            return AACResult(key=key, said="", reply="", expression="calm")

        said = vocab.text(card.label, lang)
        reply = vocab.text(card.reply, lang)
        action = card.action
        expression = card.expression

        # yes / no answer a pending offer first
        if key == "yes":
            if self.pending_offer:
                action = f"navigate:{self.pending_offer}"
            else:
                reply = vocab.text(_YES_PLAIN, lang)
            self.pending_offer = ""
        elif key == "no":
            if self.pending_offer:
                reply = vocab.text(_NO_OFFER, lang)
            self.pending_offer = ""
        else:
            self.pending_offer = ""

        followups = [k for k in card.followups if k in vocab.CARDS][:3]
        return AACResult(
            key=key, said=said, reply=reply, expression=expression,
            tts_style="very_slow" if key == "dont_understand" else "soft",
            action=action, followups=followups, feeling=card.feeling,
            essential=card.protected)
