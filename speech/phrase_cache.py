"""
Wanees — spoken-phrase cache (offline Egyptian Arabic).

No open, Raspberry-Pi-sized TTS model speaks natural Egyptian Arabic yet, so
the natural Egyptian voice comes from an online neural voice. To keep the
robot talking in that same voice when the internet drops, every short phrase
it synthesises is saved here and replayed from disk next time.

The fixed vocabulary — all AAC replies, greetings, game prompts — can be
generated ahead of time with  scripts/prewarm_speech_cache.py , after which
the essential interaction works fully offline in Egyptian Arabic.
"""

import hashlib
import os
import shutil
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "speech_cache"
MAX_CHARS = 220               # only short, reusable phrases are cached
MAX_BYTES = 150 * 1024 * 1024  # trimmed oldest-first beyond this


def _key(text: str, voice: str, rate: str) -> str:
    raw = f"{voice}|{rate}|{' '.join(text.split())}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()


def path_for(text: str, voice: str, rate: str) -> Path:
    return CACHE_DIR / f"{_key(text, voice, rate)}.mp3"


def get(text: str, voice: str, rate: str):
    """Path of the cached audio for this exact phrase/voice/rate, or None."""
    p = path_for(text, voice, rate)
    try:
        if p.exists() and p.stat().st_size > 0:
            os.utime(p, None)            # mark as recently used
            return str(p)
    except OSError:
        pass
    return None


def put(src_mp3: str, text: str, voice: str, rate: str) -> bool:
    """Store a freshly synthesised phrase. Long one-off replies are skipped."""
    if len(text) > MAX_CHARS:
        return False
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        dst = path_for(text, voice, rate)
        tmp = dst.with_suffix(".tmp")
        shutil.copyfile(src_mp3, tmp)
        os.replace(tmp, dst)
        return True
    except OSError:
        return False


def stats() -> dict:
    files = list(CACHE_DIR.glob("*.mp3")) if CACHE_DIR.exists() else []
    return {"phrases": len(files), "bytes": sum(f.stat().st_size for f in files)}


def trim(max_bytes: int = MAX_BYTES) -> int:
    """Delete least-recently-used phrases until the cache fits. Returns count."""
    if not CACHE_DIR.exists():
        return 0
    files = sorted(CACHE_DIR.glob("*.mp3"), key=lambda f: f.stat().st_mtime)
    total = sum(f.stat().st_size for f in files)
    removed = 0
    for f in files:
        if total <= max_bytes:
            break
        try:
            total -= f.stat().st_size
            f.unlink()
            removed += 1
        except OSError:
            pass
    return removed
