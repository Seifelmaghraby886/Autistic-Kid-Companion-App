"""
EgypTalk-ASR worker — runs in the separate Python that has NVIDIA NeMo
(NeMo needs a newer PyTorch than the app, so it lives in its own environment).

The app starts this once and keeps it running. Protocol, one JSON per line:
  in : {"path": "C:/.../audio.wav"}
  out: {"text": "...", "sec": 0.23}            or  {"error": "..."}
First line out: {"ready": true, "load_sec": 5.7}

Usage: <nemo-python> egyptalk_worker.py <model.nemo>
"""
import json
import sys
import tarfile
import time

# Python 3.11.0's tarfile has no `filter` argument (added in 3.11.4); NeMo passes one.
for _name in ("extract", "extractall"):
    _orig = getattr(tarfile.TarFile, _name)

    def _wrap(self, *a, _orig=_orig, **k):
        k.pop("filter", None)
        return _orig(self, *a, **k)
    setattr(tarfile.TarFile, _name, _wrap)


def _say(obj):
    sys.__stdout__.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.__stdout__.flush()


def _text(h):
    if isinstance(h, str):
        return h
    if isinstance(h, (list, tuple)) and h:
        return _text(h[0])
    return getattr(h, "text", str(h))


def main():
    sys.stdout = sys.stderr                 # NeMo's own prints must not break the protocol
    model_path = sys.argv[1]
    t0 = time.time()
    try:
        import logging
        logging.disable(logging.WARNING)
        import torch
        from nemo.collections.asr.models import ASRModel
        model = ASRModel.restore_from(model_path, map_location="cpu")
        model.eval()
    except Exception as e:
        _say({"error": f"could not load the model: {e}"})
        return
    _say({"ready": True, "load_sec": round(time.time() - t0, 2)})
    for line in sys.stdin:
        try:
            req = json.loads(line)
            t = time.time()
            with torch.inference_mode():
                out = model.transcribe([req["path"]], batch_size=1, verbose=False)
            _say({"text": _text(out).strip(), "sec": round(time.time() - t, 3)})
        except Exception as e:
            _say({"error": str(e)})


if __name__ == "__main__":
    main()
