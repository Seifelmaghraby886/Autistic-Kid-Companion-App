"""
EgypTalk-ASR-v2 (NAMAA-Space, CC-BY-4.0) — offline Egyptian Arabic speech-to-text.

Fast (about 0.25 s per sentence on a laptop CPU) and offline. It needs NVIDIA
NeMo, which needs a newer PyTorch than the app, so it runs in its own Python
environment as a helper process (speech/egyptalk_worker.py) that stays loaded.

Config (config/app_config.json):
  "egyptalk_python": path to the python.exe that has nemo_toolkit installed
  "egyptalk_model":  path to asr-egyptian-nemo-v2.0.nemo
"""
import json
import subprocess
import threading
from pathlib import Path

import os
import sys

# Where the separate NeMo environment lives. Override with the config keys
# above or the environment variables WANEES_ASR_PYTHON / WANEES_ASR_MODEL.
# Default: ~/wanees_asr_test (Scripts/python.exe on Windows, bin/python on
# Linux / the Raspberry Pi).
_ASR_HOME = Path(os.environ.get("WANEES_ASR_HOME") or Path.home() / "wanees_asr_test")
DEFAULT_PYTHON = os.environ.get("WANEES_ASR_PYTHON") or str(
    _ASR_HOME / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python"))
DEFAULT_MODEL = os.environ.get("WANEES_ASR_MODEL") or str(
    _ASR_HOME / "models" / "asr-egyptian-nemo-v2.0.nemo")
_WORKER = Path(__file__).with_name("egyptalk_worker.py")

_lock = threading.Lock()
_proc = {"p": None, "load_sec": None}


def _paths(cfg=None):
    cfg = cfg or {}
    return (cfg.get("egyptalk_python") or DEFAULT_PYTHON,
            cfg.get("egyptalk_model") or DEFAULT_MODEL)


def available(cfg=None) -> bool:
    py, model = _paths(cfg)
    return Path(py).exists() and Path(model).exists()


def status(cfg=None) -> str:
    py, model = _paths(cfg)
    if not Path(py).exists():
        return f"NeMo python not found: {py}"
    if not Path(model).exists():
        return f"model file not found: {model}"
    p = _proc["p"]
    if p is not None and p.poll() is None:
        return f"loaded (took {_proc['load_sec']} s)"
    return "ready to load (first use takes ~6 s)"


def _start(cfg):
    py, model = _paths(cfg)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.Popen([py, str(_WORKER), model], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         text=True, encoding="utf-8", bufsize=1, creationflags=flags)
    first = json.loads(p.stdout.readline() or '{"error": "worker exited"}')
    if not first.get("ready"):
        p.kill()
        raise RuntimeError(first.get("error", "EgypTalk worker failed to start"))
    _proc["p"], _proc["load_sec"] = p, first.get("load_sec")
    return p


def _loaded() -> bool:
    p = _proc["p"]
    return p is not None and p.poll() is None


def transcribe(path: str, cfg=None, timeout: float = 30.0, wait: bool = True) -> str:
    """Text for a 16 kHz mono WAV ("" if EgypTalk is not available).
    wait=False: while the model is still loading return "" at once, so the
    next engine can answer the child."""
    if not available(cfg):
        return ""
    if not wait and not _loaded():
        if not _lock.locked():
            preload(cfg)
        return ""
    with _lock:
        p = _proc["p"]
        if p is None or p.poll() is not None:
            p = _start(cfg)
        p.stdin.write(json.dumps({"path": str(path)}, ensure_ascii=False) + "\n")
        p.stdin.flush()
        result = {}

        def read():
            try:
                result.update(json.loads(p.stdout.readline() or "{}"))
            except Exception as e:
                result["error"] = str(e)
        t = threading.Thread(target=read, daemon=True)
        t.start()
        t.join(timeout)
        if t.is_alive():
            p.kill()
            _proc["p"] = None
            raise TimeoutError("EgypTalk took too long")
    if "error" in result:
        raise RuntimeError(result["error"])
    return (result.get("text") or "").strip()


def preload(cfg=None):
    """Load the model in the background so the first sentence is fast."""
    def go():
        try:
            with _lock:
                if _proc["p"] is None or _proc["p"].poll() is not None:
                    _start(cfg)
        except Exception:
            pass
    if available(cfg):
        threading.Thread(target=go, name="egyptalk-preload", daemon=True).start()


def shutdown():
    p = _proc["p"]
    if p is not None and p.poll() is None:
        try:
            p.stdin.close()
            p.kill()
        except Exception:
            pass
    _proc["p"] = None
