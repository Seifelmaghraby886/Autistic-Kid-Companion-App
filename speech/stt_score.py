"""Character error rate for comparing speech-to-text engines (Test Lab)."""
import difflib
import re


def normalize(s: str) -> str:
    """Ignore diacritics, hamza/taa-marbuta spelling and punctuation."""
    s = re.sub(r"[\u064B-\u0652\u0640\u202a-\u202e]", "", s or "")
    s = re.sub("[أإآ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"[^\w\s]", " ", s).lower()
    return " ".join(s.split())


def cer(ref: str, hyp: str) -> float:
    """Share of characters wrong (0 = perfect)."""
    a, b = normalize(ref), normalize(hyp)
    ops = difflib.SequenceMatcher(None, a, b).get_opcodes()
    return sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in ops if op != "equal") / max(1, len(a))
