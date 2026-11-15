"""
Record acted takes of Wanees's fixed phrases with ElevenLabs.

The everyday voice is a free neural voice that cannot act. ElevenLabs can
(excited, cheerful, gentle), but its free plan only covers a few minutes of
speech a month. So the lines Wanees says again and again — greetings, praise,
game instructions, comfort lines — are recorded ONCE here and afterwards play
from disk: no key, no internet and no allowance are used at run time.

    py -3.11 scripts/build_expressive_voice.py --count           # how many characters it would use
    py -3.11 scripts/build_expressive_voice.py --samples         # a few lines in several voices, to choose one
    py -3.11 scripts/build_expressive_voice.py                   # record everything (Arabic + English)
    py -3.11 scripts/build_expressive_voice.py ar --voice <id>   # one language, a specific voice

The voice is "elevenlabs_voice_id" in config/app_config.json. Choose it
before recording everything: takes are stored per voice, so changing the
voice later means recording (and spending the allowance) again.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Ready-made male ElevenLabs voices to compare in --samples.
SAMPLE_VOICES = {
    "Brian":  "nPczCjzI2devNBz1zQrb",
    "George": "JBFqnCBsd6RMkjVDRZzb",
}
SAMPLE_LINES = {
    "ar": [("هايل! إنت عملتها!", "excited"),
           ("أهلاً يا بطل! أنا ونيس.", "happy"),
           ("أنا معاك. خلينا ناخد نفس بالراحة.", "comfort")],
    "en": [("Amazing! You did it!", "excited"),
           ("I am here with you. Let's breathe slowly.", "comfort")],
}


def phrases(lang):
    """(text, mood) for every fixed line that benefits from acting.

    The child's own card phrases ("I am hungry") are left out on purpose:
    they are the child's words and stay in the plain, even voice.
    """
    import database.db_manager as db
    from aac import interpreter, vocabulary as vocab
    from ai import local_companion
    from core.conversation import _COMFORT_OFFER, _GREETINGS
    from games.engine import GAMES, tr
    from speech.tts_engine import mood_for
    from ui import games as games_ui
    from ui.visual_schedule import _ALL_DONE

    out = [(games_ui._t("praise3", lang), "excited"),
           (games_ui._t("praise2", lang), "happy"),
           (games_ui._t("praise1", lang), "happy"),
           (games_ui._t("pick", lang), "happy"),
           (games_ui._t("pairs", lang), "happy"),
           (tr(_ALL_DONE, lang), "excited"),
           (_COMFORT_OFFER.get(lang, _COMFORT_OFFER["en"]), "comfort")]
    out += [(tr(g.how, lang), "happy") for g in GAMES]
    for table in (interpreter._NO_OFFER, interpreter._YES_PLAIN):
        out.append((vocab.text(table, lang), "calm"))
    out += [(vocab.text(line, lang), "calm") for line in interpreter._OFFER.values()]

    names = {(c.get("name") or "").split(" ")[0] for c in db.get_all_children()
             if (c.get("language") or "en") == lang} or {""}
    for name in names:
        greet = _GREETINGS.get(lang, _GREETINGS["en"]).format(name=name)
        out.append((greet.replace("  ", " ").replace(" !", "!").replace(" .", "."), "happy"))
        child = {"name": name, "language": lang}
        for _iname, keywords, replies, _f, _a in local_companion._INTENTS:
            for _ in replies[lang]:
                r = local_companion.reply(keywords[0], child)
                out.append((r["reply"], mood_for(r.get("face_expression"))))
    seen, unique = set(), []
    for text, mood in out:
        if text and text not in seen:
            seen.add(text)
            unique.append((text, mood))
    return unique


def main():
    from speech import phrase_cache
    from speech.tts_engine import _clean_speech_text, _load_tts_config, cache_expressive

    args = sys.argv[1:]
    voice = None
    if "--voice" in args:
        i = args.index("--voice")
        voice = args[i + 1]
        del args[i:i + 2]
    flags = {a for a in args if a.startswith("--")}
    langs = [a for a in args if not a.startswith("--")] or ["ar", "en"]

    if "--samples" in flags:
        out_dir = ROOT / "data" / "voice_samples"
        out_dir.mkdir(parents=True, exist_ok=True)
        used = 0
        for name, vid in SAMPLE_VOICES.items():
            for lang in langs:
                for n, (text, mood) in enumerate(SAMPLE_LINES.get(lang, []), start=1):
                    path = out_dir / f"{name}_{lang}_{n}_{mood}.mp3"
                    result = cache_expressive(text, mood, voice_id=vid, out_path=str(path))
                    used += len(text) if result == "cached" else 0
                    print(f"  {path.name}: {result}")
        print(f"samples in {out_dir}  (about {used} characters used)")
        print('Listen, then put the chosen id in "elevenlabs_voice_id" in config/app_config.json:')
        for name, vid in SAMPLE_VOICES.items():
            print(f"   {name}: {vid}")
        return

    todo = {lang: phrases(lang) for lang in langs}
    total = sum(len(_clean_speech_text(t)) for items in todo.values() for t, _ in items)
    for lang, items in todo.items():
        print(f"[{lang}] {len(items)} phrases, {sum(len(_clean_speech_text(t)) for t, _ in items)} characters")
    print(f"total: {total} characters (plus a short mood tag per phrase)")
    if "--count" in flags:
        return

    vid = voice or (_load_tts_config().get("elevenlabs_voice_id") or "default")
    print(f"voice: {vid}")
    for lang, items in todo.items():
        counts = {"exists": 0, "cached": 0, "failed": 0}
        for text, mood in items:
            result = cache_expressive(text, mood, voice_id=voice)
            counts[result.split(":")[0]] += 1
            if result.startswith("failed"):
                print(f"   {result} — {text}")
                if "401" in result or "quota" in result.lower():
                    print("   stopping: the key was refused or the allowance is used up")
                    print(f"[{lang}] {counts}")
                    return
        print(f"[{lang}] {counts}")
    s = phrase_cache.stats()
    print(f"cache: {s['phrases']} phrases, {s['bytes'] / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
