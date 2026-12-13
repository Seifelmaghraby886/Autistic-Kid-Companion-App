"""
Generate the standard test recordings and measure them.

    python batch_test.py --phase screen     # every prebuilt + shortlisted library voice, 1 sentence
    python batch_test.py --phase core       # promising voices x the 10 core sentences
    python batch_test.py --phase styles     # promising voices x styles A-E (2 sentences)
    python batch_test.py --phase models     # the same voice/sentences on every TTS model
    python batch_test.py --phase extra      # long/short/question/mixed/numbers/pauses
    python batch_test.py --phase repeat     # repeated runs: latency consistency, streaming
    python batch_test.py --phase all

Resumable: a recording that already succeeded is skipped. Every attempt, failed
or not, is one line in results.jsonl. Audio: samples/<model>/<voice>/<id>__<style>.wav
"""
import argparse
import io
import json
import sys
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

from dataset import ALL_SENTENCES, CORE, DEFAULT_STYLE, EXTRA, STYLES
from gemini_tts import MODELS, PREBUILT_VOICES, GeminiTTS, TTSError, save_sample

LAB = Path(__file__).resolve().parent
RESULTS = LAB / "results.jsonl"
FLASH, LITE = "gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"

# Library voices chosen from their official metadata (female, Egyptian Arabic,
# young adult, warm / friendly / companion), best fit first.
LIBRARY_SHORTLIST = ["ar-eg-assistant-12", "ar-eg-assistant-1", "ar-eg-assistant-7",
                     "ar-eg-commercial-10", "ar-eg-commercial-9", "ar-eg-training-5",
                     "ar-eg-csagent-3", "ar-eg-training-9"]
# Prebuilt voices whose official descriptor fits a warm companion; their gender
# is NOT given by Google, so only those that MEASURE as female go further.
WARM_PREBUILT = ["Leda", "Aoede", "Achernar", "Vindemiatrix", "Sulafat", "Achird", "Despina",
                 "Callirrhoe", "Autonoe", "Zephyr", "Laomedeia"]
FEMALE_F0 = 185.0          # above: likely female; 150-185: unclear (listen); below: likely male


def median_f0(wav_bytes: bytes):
    """Median pitch (Hz) of the voiced parts — an objective check of 'female'."""
    try:
        with wave.open(io.BytesIO(wav_bytes)) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    except Exception:
        return None
    frame, hop = int(0.04 * sr), int(0.02 * sr)
    lo, hi = int(sr / 400), int(sr / 70)
    energy_gate = 0.1 * np.sqrt(np.mean(x ** 2) + 1e-9)
    f0s = []
    for i in range(0, len(x) - frame, hop):
        f = x[i:i + frame] - x[i:i + frame].mean()
        if np.sqrt(np.mean(f ** 2)) < energy_gate:
            continue
        ac = np.correlate(f, f, "full")[frame - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.45:
            f0s.append(sr / lag)
    return round(float(np.median(f0s)), 1) if len(f0s) > 5 else None


def load_results():
    out = []
    if RESULTS.exists():
        for line in RESULTS.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def done_keys(results):
    return {(r["model"], r["voice"], r["sample_id"], r["style_id"], r.get("streamed", False),
             r.get("run", 0)) for r in results if r.get("ok")}


class Runner:
    def __init__(self, pause=1.0):
        self.g = GeminiTTS()
        self.results = load_results()
        self.done = done_keys(self.results)
        self.pause = pause
        self.blocked = None
        self.blocked_models = {}

    def one(self, phase, model, voice, sample_id, text, style_id, stream=False, run=0):
        key = (model, voice, sample_id, style_id, stream, run)
        if key in self.done or self.blocked or model in self.blocked_models:
            return None
        style = STYLES.get(style_id, "")
        rec = {"ts": datetime.now().isoformat(timespec="seconds"), "phase": phase, "model": model,
               "voice": voice, "voice_kind": "library" if voice.startswith("ar-eg-") else "prebuilt",
               "sample_id": sample_id, "style_id": style_id, "text": text, "style": style,
               "streamed": stream, "run": run}
        for attempt in range(4):
            try:
                r = self.g.synthesize(model, voice, text, style, stream=stream)
                path = save_sample(r, sample_id + (f"_run{run}" if run else "")
                                   + ("_stream" if stream else ""), style_id)
                rec.update(ok=True, ttfa=round(r.ttfa, 3), total=round(r.total, 3),
                           duration=round(r.duration, 3), chunks=r.chunks,
                           cost=round(r.est_cost, 6), usage=r.usage, f0=median_f0(r.wav),
                           path=str(path.relative_to(LAB)), attempts=attempt + 1)
                break
            except TTSError as e:
                rec.update(ok=False, error_kind=e.kind, error=str(e)[:300], attempts=attempt + 1)
                if e.kind == "quota" and "per day" in str(e).lower():
                    # a daily limit will not clear by waiting: stop using this model today
                    self.blocked_models[model] = str(e)[:300]
                    print(f"    BLOCKED {model}: daily request limit reached", flush=True)
                    break
                if e.kind == "quota":
                    wait = 20 * (attempt + 1)
                    print(f"    quota/rate limit — waiting {wait}s", flush=True)
                    time.sleep(wait)
                    continue
                if e.kind in ("network", "server"):
                    time.sleep(3)
                    continue
                if e.kind == "auth":
                    self.blocked = f"auth: {e}"
                break
        self.results.append(rec)
        with RESULTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if rec.get("ok"):
            self.done.add(key)
            print(f"  ok   {model:28} {voice:22} {sample_id:10} {style_id:13} "
                  f"ttfa {rec['ttfa']:5.2f}s total {rec['total']:5.2f}s audio {rec['duration']:5.2f}s "
                  f"f0 {rec['f0']}", flush=True)
        else:
            print(f"  FAIL {model:28} {voice:22} {sample_id:10} {rec['error_kind']}: {rec['error'][:120]}",
                  flush=True)
        time.sleep(self.pause)
        return rec

    # ── selections that depend on earlier phases ─────────────────────
    def female_prebuilt(self):
        """Prebuilt voices from WARM_PREBUILT whose screening recording measured as female."""
        out = []
        for v in WARM_PREBUILT:
            f0s = [r["f0"] for r in self.results if r.get("ok") and r["voice"] == v and r.get("f0")]
            if f0s and np.median(f0s) >= FEMALE_F0:
                out.append(v)
        return out

    def promising(self, n_library=8, n_prebuilt=3):
        return LIBRARY_SHORTLIST[:n_library] + self.female_prebuilt()[:n_prebuilt]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", default="all",
                    choices=["screen", "core", "styles", "models", "extra", "repeat", "all"])
    ap.add_argument("--pause", type=float, default=1.0, help="seconds between requests")
    a = ap.parse_args()
    R = Runner(a.pause)
    phases = ["screen", "core", "styles", "models", "extra", "repeat"] if a.phase == "all" else [a.phase]
    s01 = dict(CORE)["s01"]
    for ph in phases:
        print(f"\n=== phase: {ph} ===", flush=True)
        if ph == "screen":
            for v in list(PREBUILT_VOICES) + LIBRARY_SHORTLIST:
                R.one(ph, FLASH, v, "s01", s01, DEFAULT_STYLE)
        elif ph == "core":
            for v in R.promising():
                for sid, text in CORE:
                    R.one(ph, FLASH, v, sid, text, DEFAULT_STYLE)
        elif ph == "styles":
            for v in R.promising(n_library=5, n_prebuilt=2):
                for sid in ("s01", "s04"):
                    for st in STYLES:
                        R.one(ph, FLASH, v, sid, dict(CORE)[sid], st)
        elif ph == "models":
            pre = (R.female_prebuilt() or ["Leda"])[0]
            for m in MODELS:
                for sid in ("s01", "s04", "s09"):
                    R.one(ph, m, pre, sid, dict(CORE)[sid], DEFAULT_STYLE)
            for v in LIBRARY_SHORTLIST:
                for sid in ("s01", "s04"):
                    R.one(ph, LITE, v, sid, dict(CORE)[sid], DEFAULT_STYLE)
        elif ph == "extra":
            for v in LIBRARY_SHORTLIST[:3] + R.female_prebuilt()[:1]:
                for sid, text in EXTRA:
                    R.one(ph, FLASH, v, sid, text, DEFAULT_STYLE)
        elif ph == "repeat":
            text = dict(CORE)["s06"]
            for m in (FLASH, LITE):
                for run in range(1, 6):
                    R.one(ph, m, LIBRARY_SHORTLIST[0], "s06", text, DEFAULT_STYLE, stream=True, run=run)
                for run in range(1, 4):
                    R.one(ph, m, LIBRARY_SHORTLIST[0], "s06", text, DEFAULT_STYLE, stream=False, run=run)
        if R.blocked:
            print(f"\nBLOCKED — {R.blocked}")
            sys.exit(2)
    for m, why in R.blocked_models.items():
        print(f"\nBLOCKED {m}: {why}")
    ok = sum(1 for r in R.results if r.get("ok"))
    print(f"\nrecordings ok: {ok}, attempts: {len(R.results)}")


if __name__ == "__main__":
    main()
