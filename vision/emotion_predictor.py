"""
Wanees Emotion Predictor
Loads trained TF/Keras model and predicts emotion from face crop.
"""

import json
import numpy as np
import cv2
from pathlib import Path


MODEL_PATH = Path(__file__).parent.parent / "models" / "emotion_model.h5"
LABELS_PATH = Path(__file__).parent.parent / "models" / "labels.json"
TFLITE_PATH = Path(__file__).parent.parent / "models" / "emotion_model.tflite"


def _load_tflite_interpreter():
    """A TensorFlow-Lite interpreter for the small .tflite model, or None.

    This is the path for the Raspberry Pi: `ai-edge-litert` / `tflite-runtime`
    is a few MB and loads in well under a second, while full TensorFlow costs
    hundreds of MB of RAM and tens of seconds. Full TensorFlow's bundled
    interpreter is used only when WANEES_EMOTION_BACKEND=tflite asks for it.
    """
    if not TFLITE_PATH.exists():
        return None
    for module, attr in (("ai_edge_litert.interpreter", "Interpreter"),
                         ("tflite_runtime.interpreter", "Interpreter")):
        try:
            cls = getattr(__import__(module, fromlist=[attr]), attr)
            interp = cls(model_path=str(TFLITE_PATH), num_threads=2)
            interp.allocate_tensors()
            return interp
        except Exception:
            continue
    import os
    if os.environ.get("WANEES_EMOTION_BACKEND", "").lower() == "tflite":
        try:
            import tensorflow as tf
            interp = tf.lite.Interpreter(model_path=str(TFLITE_PATH), num_threads=2)
            interp.allocate_tensors()
            return interp
        except Exception as e:
            print(f"[Wanees] TFLite interpreter unavailable: {e}")
    return None

# UI mapping: model labels → app labels
MODEL_TO_APP = {
    "Natural": "neutral",
    "natural": "neutral",
    "neutral": "neutral",
    "anger":   "anger",
    "fear":    "fear",
    "joy":     "happy",
    "sadness": "sadness",
    "surprise":"surprise",
}


# Returned instead of a label when no real prediction could be made. Callers
# must show "not available" — never a placeholder emotion.
UNAVAILABLE = "unavailable"


class EmotionPredictor:
    _instance = None
    _model = None
    _labels = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_model()
        return cls._instance

    def _load_model(self):
        self._tflite = None
        try:
            if LABELS_PATH.exists():
                with open(LABELS_PATH) as f:
                    self._labels = json.load(f)
            self._tflite = _load_tflite_interpreter()
            if self._tflite is not None:
                print(f"[Wanees] Emotion model loaded (TFLite): {TFLITE_PATH}")
                return
        except Exception as e:
            print(f"[Wanees] TFLite load error: {e}")
            self._tflite = None
        try:
            import tensorflow as tf
            if MODEL_PATH.exists():
                self._model = tf.keras.models.load_model(str(MODEL_PATH), compile=False)
                print(f"[Wanees] Emotion model loaded: {MODEL_PATH}")
            else:
                print(f"[Wanees] Emotion model not found at {MODEL_PATH}. Run ml_training first.")
                self._model = None

            if LABELS_PATH.exists():
                with open(LABELS_PATH) as f:
                    self._labels = json.load(f)
            else:
                self._labels = ["anger", "fear", "joy", "neutral", "sadness", "surprise"]
        except ImportError:
            print("[Wanees] TensorFlow not available. Emotion detection disabled.")
            self._model = None
            self._labels = ["anger", "fear", "joy", "neutral", "sadness", "surprise"]
        except Exception as e:
            print(f"[Wanees] Model load error: {e}")
            self._model = None

    def is_loaded(self) -> bool:
        return self._model is not None or getattr(self, "_tflite", None) is not None

    def backend(self) -> str:
        if getattr(self, "_tflite", None) is not None:
            return "tflite"
        return "keras" if self._model is not None else "none"

    def _predict_tflite(self, face_crop):
        inp = self._tflite.get_input_details()[0]
        out = self._tflite.get_output_details()[0]
        _, h, w, channels = inp["shape"]
        img = cv2.resize(face_crop, (int(w), int(h)))
        if channels == 1:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[..., np.newaxis]
        else:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        x = img.astype(np.float32) / 255.0
        if inp["dtype"] == np.uint8:                   # fully-quantised model
            scale, zero = inp["quantization"]
            x = np.clip(np.round(x / scale + zero), 0, 255).astype(np.uint8)
        self._tflite.set_tensor(inp["index"], x[np.newaxis])
        self._tflite.invoke()
        preds = self._tflite.get_tensor(out["index"])[0].astype(np.float32)
        if out["dtype"] == np.uint8:
            scale, zero = out["quantization"]
            preds = (preds - zero) * scale
        return preds

    def predict(self, face_crop: np.ndarray) -> tuple:
        """
        Returns (emotion_str, confidence, {label: prob}) tuple.
        Falls back to neutral if model not loaded.
        """
        if getattr(self, "_tflite", None) is not None:
            try:
                preds = self._predict_tflite(face_crop)
                idx = int(np.argmax(preds))
                label = self._labels[idx] if idx < len(self._labels) else "neutral"
                probs = {MODEL_TO_APP.get(lbl, lbl): float(preds[i])
                         for i, lbl in enumerate(self._labels)}
                return MODEL_TO_APP.get(label, label), float(preds[idx]), probs
            except Exception as e:
                print(f"[Predictor error] {e}")
                return UNAVAILABLE, 0.0, {}

        if self._model is None:
            return self._random_fallback()

        try:
            # Determine input size from model
            input_shape = self._model.input_shape
            h = input_shape[1] or 96
            w = input_shape[2] or 96
            channels = input_shape[3] or 3

            # Preprocess
            img = cv2.resize(face_crop, (w, h))
            if channels == 1:
                img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                img = img[..., np.newaxis]
            else:
                img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

            img = img.astype(np.float32) / 255.0
            img = np.expand_dims(img, axis=0)

            preds = self._model.predict(img, verbose=0)[0]
            idx = int(np.argmax(preds))
            conf = float(preds[idx])
            label = self._labels[idx] if idx < len(self._labels) else "neutral"
            label = MODEL_TO_APP.get(label, label)

            probs = {}
            for i, lbl in enumerate(self._labels):
                mapped = MODEL_TO_APP.get(lbl, lbl)
                probs[mapped] = float(preds[i])

            return label, conf, probs

        except Exception as e:
            print(f"[Predictor error] {e}")
            return UNAVAILABLE, 0.0, {}

    def _random_fallback(self) -> tuple:
        """No model -> no prediction. A made-up "neutral 50 %" would be shown
        to parents as if it were a measurement, so nothing is returned."""
        return UNAVAILABLE, 0.0, {}
