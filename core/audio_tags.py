"""Emotion tags for the voice, e.g. "[gasps] You came back!".

ElevenLabs' v3 model acts them out. Everywhere else they must disappear:
on screen, in the conversation history, and for voices that would read
"gasps" aloud. Only English-letter tags count, so Arabic text in brackets
is never touched.
"""
import re

# Tags Wanees is allowed to use (offered to the AI in the prompt).
ALLOWED_TAGS = ["[excited]", "[happy]", "[laughs]", "[gasps]", "[sighs]",
                "[whispers]", "[curious]", "[sad]", "[gently]", "[surprised]"]

_TAG_RE = re.compile(r"\[[A-Za-z][A-Za-z ,'-]{1,28}\]")


def strip_audio_tags(text: str) -> str:
    if not text:
        return text
    return re.sub(r"\s{2,}", " ", _TAG_RE.sub("", text)).strip()


def has_audio_tag(text: str) -> bool:
    return bool(text and _TAG_RE.search(text))
