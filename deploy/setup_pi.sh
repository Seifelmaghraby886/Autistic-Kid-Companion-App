#!/usr/bin/env bash
# One-time Raspberry Pi setup for Wanees.
#   Target: Raspberry Pi 5 (8 GB recommended), Raspberry Pi OS 64-bit (Bookworm).
#   A 64-bit OS is required (PySide6 has no 32-bit ARM wheels).
#   Run from the app folder:   bash deploy/setup_pi.sh
#
# NOTE: this script has been written and reviewed but NOT yet executed on a
# real Pi 5 (development so far is on Windows). Treat the first run as a test.
set -e
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$APP_DIR"

echo "== 1/6 System packages =="
sudo apt-get update
sudo apt-get install -y \
    python3-venv python3-dev build-essential \
    portaudio19-dev libasound2-dev \
    espeak-ng flac \
    fonts-noto-color-emoji fonts-noto-core \
    libgl1 libxcb-cursor0 v4l-utils \
    python3-lgpio

echo "== 2/6 Python environment =="
# --system-site-packages lets the venv see the OS-provided lgpio (Pi 5 GPIO).
python3 -m venv --system-site-packages .venv
.venv/bin/pip install --upgrade pip wheel
.venv/bin/pip install -r deploy/requirements-pi.txt

echo "== 3/6 Emotion model runtime (small) =="
# The 2.9 MB TFLite model + LiteRT replaces full TensorFlow on the robot:
# ~6 ms/face and a few MB of RAM instead of ~440 MB and a 20+ s load.
.venv/bin/pip install ai-edge-litert \
    || .venv/bin/pip install tflite-runtime \
    || echo "!! No TFLite runtime installed — camera emotion screens will say 'not available'"

echo "== 4/6 Pi settings =="
.venv/bin/python - <<'EOF'
import json
p = "config/app_config.json"
cfg = json.load(open(p, encoding="utf-8"))
cfg["reduce_motion"] = True          # static backgrounds: saves GPU/CPU
cfg["kiosk_mode"] = True
cfg["auto_start_child"] = True
cfg.setdefault("whisper_model", "small")   # 'medium' is too slow on a Pi CPU
json.dump(cfg, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("config updated: reduce_motion, kiosk_mode, auto_start_child, whisper_model=small")
EOF

echo "== 5/6 Launcher + autostart on boot =="
chmod +x run_wanees.sh
mkdir -p "$HOME/.config/autostart"
sed "s|__APP_DIR__|$APP_DIR|g" deploy/wanees.desktop > "$HOME/.config/autostart/wanees.desktop"

echo "== 6/6 Hardware check =="
echo "-- model:";       tr -d '\0' < /proc/device-tree/model; echo
echo "-- cameras:";     v4l2-ctl --list-devices 2>/dev/null || echo "   none found"
echo "-- microphones:"; arecord -l 2>/dev/null || echo "   none found"
echo "-- speakers:";    aplay -l 2>/dev/null || echo "   none found"
.venv/bin/python -c "import PySide6, cv2, pygame; print('core imports OK')"
.venv/bin/python -c "
from core import platform_info; print('mode:', platform_info.summary())
from hardware import get_hardware; print('body:', get_hardware().status().as_dict())"
.venv/bin/python -m unittest discover -s tests 2>&1 | tail -3

cat <<'EOF'

Done.
  * While online, cache Wanees's fixed phrases so he keeps his Egyptian voice offline:
        .venv/bin/python scripts/prewarm_speech_cache.py
  * Motors stay OFF until you enter your wiring in config/hardware_config.json
    and set "motion_enabled": true.
  * Reboot and Wanees opens by itself:   sudo reboot
  * Run it now manually with:            ./run_wanees.sh
EOF
