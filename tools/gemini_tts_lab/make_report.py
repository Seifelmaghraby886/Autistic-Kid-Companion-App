"""
Build MEASUREMENTS.md and comparison.csv from results.jsonl (+ human_scores.json).

Automated measurements only come from real API calls recorded in results.jsonl.
Human listening scores come only from human_scores.json (the Listen & score tab)
and are shown in separate columns — never mixed into the automated numbers.
"""
import csv
import json
import statistics as st
from pathlib import Path

from gemini_tts import AUDIO_TOKENS_PER_SECOND, MODELS, PREBUILT_VOICES

LAB = Path(__file__).resolve().parent
CRITERIA = ["Egyptian pronunciation", "Naturalness", "Female voice suitability", "Warmth",
            "Emotional expression", "Clarity", "Consistency"]
FEMALE_F0, MALE_F0 = 185.0, 150.0


def load():
    res = [json.loads(l) for l in (LAB / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    try:
        human = json.loads((LAB / "human_scores.json").read_text(encoding="utf-8"))
    except Exception:
        human = {}
    try:
        lib = {v["id"]: v for v in json.loads((LAB / "voice_library_ar-EG.json").read_text(encoding="utf-8"))}
    except Exception:
        lib = {}
    return res, human, lib


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def f(x, nd=2, unit=""):
    return "—" if x is None else f"{x:.{nd}f}{unit}"


def latency_score(sec):
    """10 = first audio within 1 s; -2 per extra second; 1 at 5.5 s or more."""
    return None if sec is None else max(1, min(10, round(10 - (sec - 1) * 2)))


def gender_of(voice, lib, f0):
    if voice in lib:
        return f"{lib[voice].get('gender')} (Google metadata)"
    if f0 is None:
        return "unknown"
    if f0 >= FEMALE_F0:
        return f"likely female (pitch {f0:.0f} Hz)"
    if f0 < MALE_F0:
        return f"likely male (pitch {f0:.0f} Hz)"
    return f"unclear (pitch {f0:.0f} Hz) — listen"


def main():
    res, human, lib = load()
    ok = [r for r in res if r.get("ok")]
    lines = ["# Gemini TTS — measurements", "",
             f"All numbers below come from {len(res)} real API calls recorded in `results.jsonl` "
             f"({len(ok)} succeeded). Nothing is estimated except cost (from Google's published "
             "prices and the token counts the API returned).", ""]

    # ── per model ───────────────────────────────────────────────────
    lines += ["## Per model", "",
              "| Model | Calls | Failed | First audio, streamed (median / p90) | Total, not streamed "
              "(median) | Audio (mean) | Real-time factor | Cost per response | Cost per minute of speech |",
              "|---|---|---|---|---|---|---|---|---|"]
    model_rows = {}
    for m, meta in MODELS.items():
        rr = [r for r in res if r["model"] == m]
        if not rr:
            lines.append(f"| `{m}` | 0 | — | not tested | | | | | |")
            continue
        good = [r for r in rr if r.get("ok")]
        fail = len(rr) - len(good)
        ttfa_s = [r["ttfa"] for r in good if r.get("streamed")]
        tot_u = [r["total"] for r in good if not r.get("streamed")]
        dur = [r["duration"] for r in good]
        rtf = [r["total"] / r["duration"] for r in good if r.get("duration")]
        cost = [r["cost"] for r in good]
        per_min = meta["price_out"] * AUDIO_TOKENS_PER_SECOND * 60 / 1e6
        model_rows[m] = {"ttfa": st.median(ttfa_s) if ttfa_s else None,
                         "total": st.median(tot_u) if tot_u else None}
        lines.append(f"| `{m}` | {len(rr)} | {fail} ({fail / len(rr) * 100:.0f}%) | "
                     f"{f(st.median(ttfa_s) if ttfa_s else None, 2, ' s')} / {f(pct(ttfa_s, .9), 2, ' s')} | "
                     f"{f(st.median(tot_u) if tot_u else None, 2, ' s')} | {f(st.mean(dur) if dur else None, 2, ' s')} | "
                     f"{f(st.median(rtf) if rtf else None, 2)} | ${f(st.mean(cost) if cost else None, 5)} | "
                     f"${per_min:.3f} |")
    lines += ["", "Real-time factor = generation time / audio length (below 1 means faster than speech). "
              "Cost per minute of speech uses the 2026 Standard price (audio = 25 tokens/s); "
              "Google lists the 3.8 prices as doubling from 2027-01-01. The free tier is $0.", ""]

    errs = [r for r in res if not r.get("ok")]
    if errs:
        lines += ["### Failures", "", "| Model | Voice | Kind | Message |", "|---|---|---|---|"]
        for r in errs[:40]:
            lines.append(f"| `{r['model']}` | {r['voice']} | {r.get('error_kind')} | "
                         f"{(r.get('error') or '')[:140].replace('|', '/')} |")
        lines.append("")

    # ── repeat runs (consistency) ───────────────────────────────────
    rep = [r for r in ok if r.get("phase") == "repeat"]
    if rep:
        lines += ["## Repeated runs (same voice, same sentence)", "",
                  "| Model | Mode | Runs | First audio (mean ± sd) | Total (mean ± sd) | Audio length (mean ± sd) |",
                  "|---|---|---|---|---|---|"]
        for m in sorted({r["model"] for r in rep}):
            for mode in (True, False):
                g = [r for r in rep if r["model"] == m and r.get("streamed") == mode]
                if len(g) < 2:
                    continue
                def ms(k):
                    xs = [r[k] for r in g]
                    return f"{st.mean(xs):.2f} ± {st.stdev(xs):.2f} s"
                lines.append(f"| `{m}` | {'streamed' if mode else 'whole file'} | {len(g)} | {ms('ttfa')} | "
                             f"{ms('total')} | {ms('duration')} |")
        lines.append("")

    # ── per voice ───────────────────────────────────────────────────
    lines += ["## Per voice (automated) and your listening scores (separate)", "",
              "Automated: pitch, gender check, latency, cost. Human columns stay empty until you score "
              "the voice in the app's *Listen & score* tab.", ""]
    head = ["Voice", "Kind", "Gender check", "Recordings", "Total time (median)", "Latency score",
            "Cost score"] + [f"YOU: {c}" for c in CRITERIA]
    lines += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    rows = []
    cheapest = min(MODELS[m]["price_out"] for m in MODELS)
    for v in sorted({r["voice"] for r in ok}, key=lambda x: (not x.startswith("ar-eg"), x)):
        g = [r for r in ok if r["voice"] == v and r["model"] == "gemini-3.8-flash-tts"] or \
            [r for r in ok if r["voice"] == v]
        f0s = [r["f0"] for r in g if r.get("f0")]
        f0 = st.median(f0s) if f0s else None
        tot = st.median([r["total"] for r in g])
        cost_score = round(10 * cheapest / MODELS[g[0]["model"]]["price_out"])
        h = human.get(v, {})
        row = [v, "library" if v in lib else "prebuilt", gender_of(v, lib, f0), len(g), f"{tot:.2f} s",
               latency_score(tot), cost_score] + [h.get(c, "") for c in CRITERIA]
        rows.append(row)
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    lines += ["", "Latency score: 10 = audio ready within 1 s, minus 2 per extra second. "
              "Cost score: 10 = cheapest model's audio price. Both are automated; they say nothing "
              "about how good the voice sounds.", ""]

    # ── cost scenarios ──────────────────────────────────────────────
    lines += ["## Operating cost (2026 Standard prices; 2027 prices in brackets)", "",
              "Assumes an average reply of 4 s of speech and ~40 input tokens.", "",
              "| Model | Per reply | Per 20-reply conversation | 100 replies a day for 30 days |",
              "|---|---|---|---|"]
    for m, meta in MODELS.items():
        per = (40 * meta["price_in"] + 4 * AUDIO_TOKENS_PER_SECOND * meta["price_out"]) / 1e6
        later = per * 2 if m.startswith("gemini-3.8") else per
        lines.append(f"| `{m}` | ${per:.5f} (${later:.5f}) | ${per * 20:.4f} (${later * 20:.4f}) | "
                     f"${per * 3000:.2f} (${later * 3000:.2f}) |")
    lines.append("")
    (LAB / "MEASUREMENTS.md").write_text("\n".join(lines), encoding="utf-8")
    with (LAB / "comparison.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        w.writerows(rows)
    print(f"MEASUREMENTS.md and comparison.csv written ({len(res)} calls, {len(rows)} voices)")


if __name__ == "__main__":
    main()
