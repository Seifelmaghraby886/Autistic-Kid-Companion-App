"""
Wanees VLM Emotion Detector
Vision-Language Model analysis of visible facial EXPRESSION cues (not feelings).
Uses the child-safe vision route in ai/multi_provider.generate_vision (Groq);
Gemini is a restricted provider and is skipped unless the developer allows it.
Off unless a parent switched "cloud image analysis" on.
"""

import io
import json
import re
from PySide6.QtCore import QObject, Signal, QThread


VLM_PROMPT = """Analyze the face in this image. You are helping support an autistic child.

Output ONLY this JSON (no markdown, no explanation):
{
  "emotion": "happy|calm|sad|fear|anger|surprise|neutral",
  "confidence": 0.85,
  "secondary_emotion": "tired|focused|excited|content|or empty string",
  "description": "1-2 sentence observation of facial cues",
  "body_language": "1 sentence on posture/gesture if visible, else empty",
  "suggested_action": "1 sentence — what Wanees could do to help right now"
}

Describe only what is visible (smile, frown, eyes, posture). Do NOT claim to know what
the child feels and do NOT diagnose: facial expressions of autistic children often do not
match their feelings. Keep the wording kind and non-clinical, and set confidence low
(0.3-0.6) unless the expression is very clear."""


def _frame_to_jpeg_bytes(frame) -> bytes:
    """Convert OpenCV BGR frame to JPEG bytes."""
    try:
        import cv2
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if ok:
            return buf.tobytes()
    except Exception as e:
        print(f"[Frame encode error: {e}]")
    return b""


def analyze_frame(frame, child_context: dict = None) -> dict:
    """Analyze a video frame using VLM. Returns rich emotion analysis dict."""
    img_bytes = _frame_to_jpeg_bytes(frame)
    if not img_bytes:
        return {"error": "Could not encode frame"}

    # Privacy gate: a camera image only leaves the robot if a parent has
    # explicitly switched cloud image analysis on for the active child.
    try:
        import database.db_manager as db
        active = db.get_setting("active_child_id")
        if not db.get_robot_prefs(active).get("cloud_vision_enabled", False):
            return {"error": "Cloud image analysis is off. A parent can turn it "
                             "on in Robot & Privacy settings."}
    except Exception:
        return {"error": "Cloud image analysis is unavailable."}

    prompt = VLM_PROMPT
    if child_context:
        # The child's name is never sent — only the age, which the model
        # needs to read a child's face sensibly.
        age = child_context.get("age", 7)
        prompt = f"You are analyzing the face of a {age}-year-old child.\n\n" + prompt

    try:
        from ai.multi_provider import generate_vision
        raw = generate_vision(img_bytes, prompt, json_mode=True)
        if not raw:
            return {"error": "VLM returned empty"}

        raw = re.sub(r'```(?:json)?', '', raw).strip()
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            data = json.loads(match.group())
            return data
        return {"error": "Could not parse VLM response"}
    except Exception as e:
        print(f"[VLM analyze error: {e}]")
        return {"error": str(e)}


class VLMEmotionWorker(QObject):
    """Background worker for VLM analysis (slow, ~1-2 sec per call)."""
    result_ready = Signal(dict)
    error_occurred = Signal(str)

    def __init__(self, frame, child_context=None):
        super().__init__()
        # Copy frame to avoid race conditions
        try:
            import numpy as np
            self._frame = np.copy(frame)
        except Exception:
            self._frame = frame
        self._child_context = child_context

    def run(self):
        try:
            result = analyze_frame(self._frame, self._child_context)
            if "error" in result:
                self.error_occurred.emit(result["error"])
            else:
                self.result_ready.emit(result)
        except Exception as e:
            self.error_occurred.emit(str(e))
