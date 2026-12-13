"""The standard test set: the same sentences for every model and voice."""

# The 10 core sentences, exactly as specified.
CORE = [
    ("s01", "إزيك يا بطل! عامل إيه النهارده؟"),
    ("s02", "شاطر أوي! أنا فخورة بيك."),
    ("s03", "تحب نلعب لعبة مع بعض؟"),
    ("s04", "متقلقش، أنا معاكي. خد وقتك براحتك."),
    ("s05", "يلا بينا نغسل سناننا، خطوة خطوة."),
    ("s06", "احكيلي، إيه أحلى حاجة حصلت معاك النهارده؟"),
    ("s07", "بص يا سيدي، عندنا لعبة جديدة النهارده!"),
    ("s08", "أنا مبسوطة إننا بنتكلم مع بعض."),
    ("s09", "مش مشكلة لو غلطت، إحنا بنتعلم كل يوم حاجة جديدة."),
    ("s10", "تحب أساعدك ولا تحب تجرب لوحدك؟"),
]

# Extra categories requested: long, short, question, excitement, reassurance,
# calm, mixed Arabic/English, numbers and names, natural pauses.
EXTRA = [
    ("x_long", "النهارده الصبح صحينا بدري، وفطرنا بيض وجبنة، وبعدين لبسنا الشنطة وروحنا المدرسة، "
               "ولما رجعنا البيت لعبنا شوية بالمكعبات، ودلوقتي هنستريح ونحكي عن يومنا."),
    ("x_short", "آه طبعاً!"),
    ("x_question", "إنت عايز تلعب بالعربيات ولا بالمكعبات؟"),
    ("x_excited", "واو! إنت خلصت البازل كله لوحدك؟ إنت بطل!"),
    ("x_reassure", "أنا هنا جنبك. مفيش حاجة تخوف. إحنا مع بعض."),
    ("x_calm", "يلا نتنفس سوا. شهيق… وزفير. براحة خالص."),
    ("x_mixed", "يلا نلعب game جديدة اسمها Memory، ونشوف مين هيكسب الأول."),
    ("x_numbers", "مريم عندها ٧ سنين، والميعاد الساعة ٥ ونص مع دكتورة سارة."),
    ("x_pauses", "استنى شوية… <short pause> كده. تمام؟ <short pause> يلا نكمل."),
]

ALL_SENTENCES = CORE + EXTRA

# Voice personalities (sent as speech_metadata.style — never spoken).
STYLES = {
    "A_cheerful":    "friendly and cheerful, a warm young Cairene woman talking to a small child",
    "B_reassuring":  "calm and reassuring, soft and slow, patient",
    "C_excited":     "excited and encouraging, proud and happy, but not exaggerated",
    "D_comforting":  "gentle and comforting, warm and tender, quiet",
    "E_normal":      "normal everyday conversational Egyptian Arabic, natural rhythm",
}
DEFAULT_STYLE = "E_normal"

# Target voice brief (used for voice design and as the base style).
TARGET_BRIEF = ("A young adult Egyptian woman from Cairo in her twenties, speaking authentic Cairene "
                "Egyptian Arabic (not Modern Standard Arabic). Friendly, cute, warm and patient, like a "
                "kind older sister talking to a small child. Natural conversational rhythm, clear "
                "pronunciation, emotionally expressive but never exaggerated. Not a news presenter, "
                "not robotic, not a child's voice.")
