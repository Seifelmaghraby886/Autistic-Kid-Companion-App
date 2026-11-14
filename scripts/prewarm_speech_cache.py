"""
Pre-generate Wanees's fixed vocabulary into the offline speech cache.

Run once while online (and again after changing voice or adding children):

    py -3.11 scripts/prewarm_speech_cache.py            # Arabic + English
    py -3.11 scripts/prewarm_speech_cache.py ar         # one language

Afterwards every AAC reply, yes/no offer, greeting, game instruction and
offline-companion line plays from disk in the same natural voice — Egyptian
Arabic included — with no internet connection.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def phrases(lang):
    """(text, style) for every fixed line Wanees can say in `lang`."""
    import database.db_manager as db
    from aac import interpreter, vocabulary as vocab
    from ai import local_companion
    from core.conversation import _COMFORT_OFFER, _GREETINGS
    from games.engine import GAMES, tr
    from ui import games as games_ui
    from ui.visual_schedule import _ALL_DONE

    out = [(p, "soft") for p in vocab.all_phrases(lang)]
    for table in (interpreter._NO_OFFER, interpreter._YES_PLAIN):
        out.append((vocab.text(table, lang), "soft"))
    out += [(vocab.text(line, lang), "soft") for line in interpreter._OFFER.values()]
    out.append((_COMFORT_OFFER.get(lang, _COMFORT_OFFER["en"]), "soft"))
    out.append((tr(_ALL_DONE, lang), "soft"))
    for g in GAMES:
        out.append((tr(g.how, lang), "soft"))
        game = g(level=3, lang=lang)
        if hasattr(game, "next_round"):
            rnd = game.next_round()
            out.append((rnd.question, "soft"))
        for item in getattr(g, "ITEMS", []):
            if g.key == "animals":
                out.append((tr(item[3], lang), "soft"))
                out.append((f"{rnd.question} {tr(item[3], lang)}", "soft"))
    for key in ("pick", "pairs", "praise1", "praise2", "praise3"):
        out.append((games_ui._t(key, lang), "soft"))

    # lines that contain the child's name: one set per child using this language
    names = {(c.get("name") or "").split(" ")[0] for c in db.get_all_children()
             if (c.get("language") or "en") == lang} or {""}
    for name in names:
        greet = _GREETINGS.get(lang, _GREETINGS["en"]).format(name=name)
        out.append((greet.replace("  ", " ").replace(" !", "!").replace(" .", "."), "soft"))
        child = {"name": name, "language": lang}
        for _iname, keywords, replies, _f, _a in local_companion._INTENTS:
            for _ in replies[lang]:
                out.append((local_companion.reply(keywords[0], child)["reply"], "soft"))
        for _ in local_companion._DEFAULT[lang]:
            out.append((local_companion.reply("zzzz", child)["reply"], "soft"))
    seen, unique = set(), []
    for text, style in out:
        if text and (text, style) not in seen:
            seen.add((text, style))
            unique.append((text, style))
    return unique


def main():
    from speech import phrase_cache
    from speech.tts_engine import cache_phrase, default_voice
    langs = sys.argv[1:] or ["ar", "en"]
    for lang in langs:
        todo = phrases(lang)
        print(f"[{lang}] voice={default_voice(lang)}  phrases={len(todo)}")
        counts = {"exists": 0, "cached": 0, "failed": 0}
        t0 = time.time()
        for text, style in todo:
            result = cache_phrase(text, lang, style)
            counts[result] += 1
            if result == "failed":
                print("   FAILED:", text)
        print(f"[{lang}] {counts}  in {time.time() - t0:.1f}s")
    s = phrase_cache.stats()
    print(f"cache: {s['phrases']} phrases, {s['bytes'] / 1e6:.2f} MB at {phrase_cache.CACHE_DIR}")


if __name__ == "__main__":
    main()
