"""Make Egyptian Arabic text easy for a TTS voice to read correctly.

The AI is told to write speakable Egyptian (ai/prompt_builder.py,
SPEECH_FRIENDLY_ARABIC); this is the safety net applied just before the text
goes to the voice. It never changes what is shown on screen.

  * digits (1 / ١) and clock times become Egyptian words: "الساعة ٦" ->
    "الساعة ستة", "5 دقايق" -> "خمس دقايق"
  * MSA spellings of numbers become Egyptian: ثلاثة -> تلاتة, ثمانية -> تمانية
  * symbols a voice would spell out (/ + = % & …) become words or pauses
  * every sentence ends with punctuation so the voice pauses naturally
"""
import re

_ONES = ["صفر", "واحد", "اتنين", "تلاتة", "أربعة", "خمسة", "ستة", "سبعة",
         "تمانية", "تسعة", "عشرة", "حداشر", "اتناشر", "تلتاشر", "أربعتاشر",
         "خمستاشر", "ستاشر", "سبعتاشر", "تمنتاشر", "تسعتاشر"]
_TENS = {2: "عشرين", 3: "تلاتين", 4: "أربعين", 5: "خمسين", 6: "ستين",
         7: "سبعين", 8: "تمانين", 9: "تسعين"}
# counted things use the short form: "خمس دقايق", "تلات مرات"
_COUNT_FORM = {3: "تلات", 4: "أربع", 5: "خمس", 6: "ست", 7: "سبع", 8: "تمن",
               9: "تسع", 10: "عشر"}
_COUNTED_NOUNS = ("دقايق", "دقائق", "ساعات", "مرات", "أيام", "ايام", "حاجات",
                  "سنين", "صور", "كروت", "نجوم", "قطع", "أسئلة", "اسئلة")

_MSA_NUMBERS = [
    (r"\bثلاثة\b", "تلاتة"), (r"\bثلاث\b", "تلات"), (r"\bثمانية\b", "تمانية"),
    (r"\bثماني\b", "تمن"), (r"\bاثنين\b", "اتنين"), (r"\bاثنان\b", "اتنين"),
    (r"\bإثنين\b", "اتنين"), (r"\bثلاثين\b", "تلاتين"), (r"\bثمانين\b", "تمانين"),
    (r"\bدقائق\b", "دقايق"),
]

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")


def number_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TENS[tens] if ones == 0 else f"{_ONES[ones]} و{_TENS[tens]}"
    if n == 100:
        return "مية"
    return str(n)          # large numbers are rare in Wanees's replies


def _time_words(h: int, m: int) -> str:
    hour = number_words(h % 12 or 12)
    if m == 0:
        return hour
    if m == 15:
        return f"{hour} وربع"
    if m == 30:
        return f"{hour} ونص"
    if m == 45:
        return f"{number_words((h + 1) % 12 or 12)} إلا ربع"
    return f"{hour} و{number_words(m)} دقيقة"


def _numbers_to_words(text: str) -> str:
    text = text.translate(_ARABIC_DIGITS)
    text = re.sub(r"\b(\d{1,2})[:.](\d{2})\b",
                  lambda m: _time_words(int(m.group(1)), int(m.group(2))), text)

    def counted(m):
        n, noun = int(m.group(1)), m.group(2)
        if n == 1:
            return f"{noun} واحدة"
        if n == 2:
            return f"{noun} اتنين"
        return f"{_COUNT_FORM.get(n, number_words(n))} {noun}"
    text = re.sub(r"\b(\d{1,3})\s+(" + "|".join(_COUNTED_NOUNS) + r")", counted, text)
    return re.sub(r"\b\d{1,3}\b", lambda m: number_words(int(m.group())), text)


def speakable_arabic(text: str) -> str:
    """Text for the voice. Only changes text that contains Arabic letters."""
    if not text or not _HAS_ARABIC.search(text):
        return text
    t = _numbers_to_words(text)
    for pat, rep in _MSA_NUMBERS:
        t = re.sub(pat, rep, t)
    t = (t.replace("%", " في المية").replace("+", " و ").replace("&", " و ")
          .replace("=", " يساوي ").replace("/", " أو ").replace("…", "، ")
          .replace("...", "، ").replace("(", "، ").replace(")", "، ")
          .replace(" - ", "، ").replace("!!", "!").replace("؟؟", "؟"))
    t = re.sub(r"\s*،\s*(،\s*)+", "، ", t)
    t = re.sub(r"\s+([،.!؟?])", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" ،")
    if t and t[-1] not in ".!؟?":
        t += "."
    return t
