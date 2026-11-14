"""
Wanees — local companion (offline conversation fallback).

A small rule-based responder that runs on the robot itself: no network, no
model download, a few microseconds per reply. It is what keeps Wanees
answering — in Egyptian Arabic or English — when the internet is down, when
every cloud provider fails, or when a parent has switched cloud AI off.

It is deliberately modest: it recognises the things a child most often says
(greetings, feelings, needs, wanting to play, questions about Wanees) and
answers warmly and safely. Anything else gets a gentle, open reply that
points to the picture cards. It never pretends to be the large model.
"""

import itertools
import re

from core.intent_router import normalize

# intent -> (keywords, {lang: [replies]}, face_expression, suggested_activity)
# Arabic keywords are written already normalised (see intent_router.normalize).
_INTENTS = [
    ("greeting",
     ["hi", "hello", "hey", "good morning", "good evening", "اهلا", "ازيك", "ازايك",
      "السلام عليكم", "صباح الخير", "مساء الخير", "هاي", "هالو", "hallo"],
     {"en": ["Hi {name}! I am happy you are here.", "Hello {name}! Good to see you."],
      "ar": ["أهلاً يا {name}! أنا مبسوط إنك هنا.", "إزيك يا {name}! وحشتني."]},
     "happy", "none"),
    ("who",
     ["who are you", "your name", "what are you", "انت مين", "اسمك ايه", "اسمك"],
     {"en": ["I am Wanees. I am your robot friend."],
      "ar": ["أنا ونيس. أنا الروبوت صاحبك."]},
     "happy", "none"),
    ("sad",
     ["sad", "cry", "crying", "upset", "unhappy", "زعلان", "زعلانه", "بعيط", "عيط",
      "حزين", "حزينه", "مضايق", "متضايق"],
     {"en": ["You feel sad. I am here with you. It is okay to be sad."],
      "ar": ["إنت زعلان. أنا معاك. عادي تبقى زعلان."]},
     "comfort", "breathing"),
    ("scared",
     ["scared", "afraid", "fear", "frightened", "خايف", "خايفه", "مرعوب", "خوف"],
     {"en": ["You feel scared. You are safe. I am right here."],
      "ar": ["إنت خايف. إنت في أمان. أنا جنبك."]},
     "comfort", "breathing"),
    ("angry",
     ["angry", "mad", "furious", "غضبان", "زهقان", "متعصب", "متنرفز"],
     {"en": ["You feel angry. That is okay. Let's breathe slowly together."],
      "ar": ["إنت متضايق. ده عادي. يلا ناخد نفس بالراحة سوا."]},
     "comfort", "breathing"),
    ("tired",
     ["tired", "sleepy", "تعبان", "تعبانه", "نعسان", "عايز انام"],
     {"en": ["You are tired. Resting is good."],
      "ar": ["إنت تعبان. الراحة حلوة."]},
     "sleepy", "none"),
    ("happy",
     ["happy", "glad", "excited", "great", "مبسوط", "مبسوطه", "فرحان", "فرحانه", "سعيد"],
     {"en": ["You are happy! That makes me happy too."],
      "ar": ["إنت مبسوط! وأنا كمان مبسوط عشانك."]},
     "happy", "none"),
    ("hungry",
     ["hungry", "food", "eat", "جعان", "جعانه", "عايز اكل", "اكل"],
     {"en": ["You are hungry. Let's ask a grown-up for something to eat."],
      "ar": ["إنت جعان. يلا نطلب أكل من حد كبير."]},
     "calm", "none"),
    ("thirsty",
     ["thirsty", "water", "drink", "عطشان", "عطشانه", "اشرب", "ميه", "مايه"],
     {"en": ["You want a drink. Let's ask for water."],
      "ar": ["إنت عايز تشرب. يلا نطلب مية."]},
     "calm", "none"),
    ("play",
     ["play", "game", "games", "fun", "العب", "نلعب", "لعبه", "العاب"],
     {"en": ["Let's play! Tap the game card and we start."],
      "ar": ["يلا نلعب! دوس على كارت الألعاب ونبدأ."]},
     "excited", "game"),
    ("thanks",
     ["thank you", "thanks", "شكرا", "متشكر", "ميرسي", "danke"],
     {"en": ["You are welcome, {name}."], "ar": ["العفو يا {name}."]},
     "happy", "none"),
    ("bye",
     ["bye", "goodbye", "see you", "مع السلامه", "باي", "سلام"],
     {"en": ["Bye {name}! I will be here when you come back."],
      "ar": ["مع السلامة يا {name}! أنا هنا لما ترجع."]},
     "happy", "none"),
    ("love",
     ["i love you", "love you", "بحبك", "احبك"],
     {"en": ["I like being with you too, {name}."],
      "ar": ["وأنا كمان بحب أقعد معاك يا {name}."]},
     "happy", "none"),
    ("how_are_you",
     ["how are you", "عامل ايه", "عامله ايه", "اخبارك"],
     {"en": ["I am good! How do you feel today?"],
      "ar": ["أنا كويس! إنت حاسس بإيه النهارده؟"]},
     "happy", "none"),
]

_DEFAULT = {
    "en": ["I am listening, {name}. You can also show me with a picture card.",
           "Tell me more, {name}. I am here.",
           "I hear you. Do you want to pick a card?"],
    "ar": ["أنا سامعك يا {name}. وممكن كمان توريني بكارت.",
           "احكيلي أكتر يا {name}. أنا معاك.",
           "أنا سامعك. تحب تختار كارت؟"],
}
_rotation = {lang: itertools.cycle(lines) for lang, lines in _DEFAULT.items()}
_pick = {}


def _matches(norm: str, keywords) -> bool:
    words = set(norm.split())
    padded = f" {norm} "
    return any((f" {k} " in padded) if " " in k else (k in words) for k in keywords)


def detect_intent(text: str) -> str:
    norm = normalize(text)
    for name, keywords, _replies, _face, _act in _INTENTS:
        if _matches(norm, [normalize(k) for k in keywords]):
            return name
    return ""


def reply(text: str, child: dict = None) -> dict:
    """A full response dict, same shape the cloud providers return."""
    child = child or {}
    lang = child.get("language", "en")
    lang = lang if lang in ("en", "ar") else "en"
    name = (child.get("name") or "").split(" ")[0]
    intent = detect_intent(text)

    face, activity, line = "calm", "none", ""
    for iname, _kw, replies, iface, iact in _INTENTS:
        if iname == intent:
            options = replies[lang]
            i = _pick.get((iname, lang), 0)
            line = options[i % len(options)]
            _pick[(iname, lang)] = i + 1
            face, activity = iface, iact
            break
    if not line:
        line = next(_rotation[lang])

    line = line.format(name=name)
    line = re.sub(r"\s+([!.،,؟?])", r"\1", line.replace(" يا !", "!").replace("  ", " "))
    if not name:                                  # tidy "Hi ! " / "يا !"
        line = re.sub(r"\s*يا\s*([!.؟])", r"\1", line).replace(" ,", ",").replace(", .", ".")
    return {
        "reply": line.strip(), "face_expression": face, "tts_style": "soft",
        "suggested_activity": activity, "comfort_mode": False,
        "parent_alert": False, "memory_update": "", "reason": f"local:{intent or 'default'}",
    }
