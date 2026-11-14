"""
Wanees — AAC vocabulary.

The built-in picture cards the child uses to talk to the robot. Design rules
(from the AAC literature summarised in docs/RESEARCH_REPORT.md):

  * few choices at a time — a home row of categories, at most six cards each;
  * the same card is always in the same place (motor planning);
  * first-person messages ("I am sad"), spoken aloud when chosen;
  * the child can ALWAYS say no, stop, ask for a break, ask for help and
    report discomfort — those cards are `protected` and a parent cannot
    hide them.

Arabic text is Egyptian colloquial (عامية مصرية), not Modern Standard Arabic.
Wanees (ونيس) is a masculine name, so his own lines use the masculine. Lines
addressed to the child avoid gendered forms where Egyptian Arabic allows it.
German falls back to English for card text.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Card:
    key: str
    category: str
    emoji: str
    label: dict            # what the card shows / the child's message
    reply: dict            # what Wanees answers
    expression: str = "calm"
    action: str = ""       # "", "navigate:<dest>", "offer:<dest>", "quiet",
    #                        "stop_all", "alert_parent", "listen", "category:<k>"
    followups: tuple = ()  # card keys offered next (max 3)
    feeling: str = ""      # logged for the parent when the card is a feeling
    color: str = "#38B8B0"
    protected: bool = False


# ── categories shown on the home row (order is fixed) ─────────────────
CATEGORIES = [
    ("feelings", "😊", {"en": "I feel",  "ar": "أنا حاسس"},  "#6B9FD4"),
    ("needs",    "🍎", {"en": "I want",  "ar": "أنا عايز"},  "#F0B040"),
    ("play",     "🎮", {"en": "Play",    "ar": "نلعب"},      "#4CAF90"),
    ("help",     "🆘", {"en": "Help",    "ar": "ساعدني"},    "#E8956D"),
]

_CARDS = [
    # ── always-available core cards ─────────────────────────────────
    Card("yes", "core", "✅", {"en": "Yes", "ar": "أيوه"},
         {"en": "Okay!", "ar": "تمام!"}, "happy", color="#4CAF90", protected=True),
    Card("no", "core", "❌", {"en": "No", "ar": "لأ"},
         {"en": "Okay. No problem.", "ar": "ماشي. مفيش مشكلة."},
         "calm", color="#D96B6B", protected=True),
    Card("break", "core", "✋", {"en": "I need a break", "ar": "محتاج راحة"},
         {"en": "Okay. We stop now. Take your time. I am here.",
          "ar": "تمام. هنوقف دلوقتي. خد وقتك. أنا هنا."},
         "comfort", action="quiet", color="#D96B6B", protected=True),
    Card("stop", "core", "🛑", {"en": "Stop", "ar": "وقف"},
         {"en": "Stopping now.", "ar": "حاضر. وقفت."},
         "calm", action="stop_all", color="#D96B6B", protected=True),

    # ── feelings ────────────────────────────────────────────────────
    Card("happy", "feelings", "😊", {"en": "I am happy", "ar": "أنا مبسوط"},
         {"en": "You are happy! That makes me happy too.",
          "ar": "إنت مبسوط! وأنا كمان مبسوط عشانك."},
         "happy", followups=("games", "music", "talk"), feeling="happy",
         color="#4CAF90"),
    Card("sad", "feelings", "😢", {"en": "I am sad", "ar": "أنا زعلان"},
         {"en": "You feel sad. I am here with you. It is okay to be sad.",
          "ar": "إنت زعلان. أنا معاك. عادي تبقى زعلان."},
         "comfort", followups=("talk", "music", "break"), feeling="sad",
         color="#6B9FD4", protected=True),
    Card("angry", "feelings", "😠", {"en": "I am angry", "ar": "أنا متضايق"},
         {"en": "You feel angry. That is okay. I am staying with you.",
          "ar": "إنت متضايق. ده عادي. أنا هفضل معاك."},
         "comfort", followups=("calm", "break", "talk"), feeling="angry",
         color="#E8956D", protected=True),
    Card("scared", "feelings", "😨", {"en": "I am scared", "ar": "أنا خايف"},
         {"en": "You feel scared. You are safe. I am right here.",
          "ar": "إنت خايف. إنت في أمان. أنا جنبك."},
         "comfort", followups=("parent", "calm", "talk"), feeling="scared",
         color="#9B8EC4", protected=True),
    Card("tired", "feelings", "😴", {"en": "I am tired", "ar": "أنا تعبان"},
         {"en": "You are tired. Resting is good.",
          "ar": "إنت تعبان. الراحة حلوة."},
         "sleepy", followups=("break", "music", "calm"), feeling="tired",
         color="#A8B8D0"),
    Card("hurt", "feelings", "🤕", {"en": "Something hurts", "ar": "في حاجة بتوجعني"},
         {"en": "Something hurts. Let's tell a grown-up now.",
          "ar": "في حاجة بتوجعك. يلا نقول لحد كبير دلوقتي."},
         "comfort", action="alert_parent", feeling="pain", color="#D96B6B",
         protected=True),

    # ── needs ───────────────────────────────────────────────────────
    Card("water", "needs", "💧", {"en": "I want water", "ar": "عايز أشرب"},
         {"en": "You want water. Let's ask for a drink.",
          "ar": "إنت عايز تشرب. يلا نطلب مية."}, "calm", color="#38B8B0"),
    Card("food", "needs", "🍎", {"en": "I am hungry", "ar": "أنا جعان"},
         {"en": "You are hungry. Let's ask for something to eat.",
          "ar": "إنت جعان. يلا نطلب أكل."}, "calm", color="#F0B040"),
    Card("toilet", "needs", "🚽", {"en": "Bathroom", "ar": "عايز الحمام"},
         {"en": "You need the bathroom. Go now, I will wait here.",
          "ar": "إنت عايز الحمام. روح دلوقتي، وأنا مستنيك هنا."},
         "calm", color="#6B9FD4", protected=True),
    Card("parent", "needs", "👨‍👩‍👧", {"en": "I want mom or dad", "ar": "عايز ماما أو بابا"},
         {"en": "You want mom or dad. Let's call them.",
          "ar": "إنت عايز ماما أو بابا. يلا نناديهم."},
         "calm", action="alert_parent", color="#D8A0E8", protected=True),
    Card("hug", "needs", "🤗", {"en": "I want a hug", "ar": "عايز حضن"},
         {"en": "You want a hug. Let's ask mom or dad for a big hug.",
          "ar": "إنت عايز حضن. يلا نطلب حضن كبير من ماما أو بابا."},
         "happy", color="#FFB347"),
    Card("sleep", "needs", "🛏️", {"en": "I want to sleep", "ar": "عايز أنام"},
         {"en": "You want to sleep. Rest well.",
          "ar": "إنت عايز تنام. نوم الهنا."}, "sleepy", color="#A8B8D0"),

    # ── play / activities (each one opens the real activity) ────────
    Card("games", "play", "🎮", {"en": "Games", "ar": "ألعاب"},
         {"en": "Yes! Let's play a game.", "ar": "يلا بينا نلعب!"},
         "excited", action="navigate:games", color="#4CAF90"),
    Card("music", "play", "🎵", {"en": "Music", "ar": "موسيقى"},
         {"en": "Okay. Let's listen to something calm.",
          "ar": "تمام. يلا نسمع حاجة هادية."},
         "happy", action="navigate:music", color="#9B8EC4"),
    Card("story", "play", "📖", {"en": "Story", "ar": "حكاية"},
         {"en": "A story! Let's find one.", "ar": "حكاية! يلا نشوف واحدة."},
         "happy", action="navigate:story", color="#E8956D"),
    Card("schedule", "play", "📅", {"en": "My day", "ar": "يومي"},
         {"en": "Let's look at your day.", "ar": "يلا نشوف يومك."},
         "calm", action="navigate:schedule", color="#A695FF"),
    Card("calm", "play", "🌿", {"en": "Calm zone", "ar": "ركن الهدوء"},
         {"en": "Let's go somewhere calm.", "ar": "يلا نروح مكان هادي."},
         "comfort", action="navigate:calm", color="#38B8B0"),
    Card("talk", "play", "💬", {"en": "Talk to me", "ar": "نتكلم"},
         {"en": "I am listening. Tell me.", "ar": "أنا سامعك. قولّي."},
         "listening", action="listen", color="#1A7FA8"),

    # ── help / discomfort ───────────────────────────────────────────
    Card("help_me", "help", "🆘", {"en": "Help me", "ar": "ساعدني"},
         {"en": "I will help. Let's call a grown-up.",
          "ar": "أنا هساعدك. يلا ننادي حد كبير."},
         "comfort", action="alert_parent", color="#E8956D", protected=True),
    Card("too_loud", "help", "🔊", {"en": "Too loud", "ar": "الصوت عالي"},
         {"en": "Too loud. I will be quiet now.",
          "ar": "الصوت عالي. أنا هسكت دلوقتي."},
         "comfort", action="quiet", feeling="overwhelmed", color="#E8956D",
         protected=True),
    Card("too_bright", "help", "💡", {"en": "Too bright", "ar": "النور قوي"},
         {"en": "Too bright. Let's tell a grown-up.",
          "ar": "النور قوي. يلا نقول لحد كبير."},
         "comfort", action="alert_parent", feeling="overwhelmed",
         color="#F0C040", protected=True),
    Card("dont_understand", "help", "❓", {"en": "I don't understand", "ar": "مش فاهم"},
         {"en": "That's okay. I will say it again, slowly.",
          "ar": "مفيش مشكلة. هقولها تاني بالراحة."},
         "thinking", action="repeat", color="#6B9FD4", protected=True),
    Card("leave_me", "help", "🚪", {"en": "Leave me alone", "ar": "سيبني لوحدي"},
         {"en": "Okay. I will be quiet. I am here if you want me.",
          "ar": "حاضر. أنا هسكت. ولو عايزني أنا موجود."},
         "calm", action="quiet", color="#A8B8D0", protected=True),
    Card("dont_like", "help", "👎", {"en": "I don't like this", "ar": "مش عاجبني ده"},
         {"en": "You don't like this. We can stop.",
          "ar": "مش عاجبك ده. ممكن نوقف."},
         "comfort", action="stop_all", color="#D96B6B", protected=True),
]

CARDS = {c.key: c for c in _CARDS}
CORE_KEYS = ("yes", "no", "break", "stop")


def cards_in(category: str):
    return [c for c in _CARDS if c.category == category]


def text(mapping: dict, lang: str) -> str:
    """Pick a language; German and unknown languages fall back to English."""
    return mapping.get(lang) or mapping.get("en", "")


def all_phrases(lang: str):
    """Every fixed line Wanees can say from the AAC layer (for pre-caching)."""
    out = []
    for c in _CARDS:
        out.append(text(c.reply, lang))
    return [p for p in dict.fromkeys(out) if p]
