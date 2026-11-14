"""
Wanees OS — shared diagnostic log.

Every important step of the voice pipeline calls `log()`. It prints to the
console AND appends to `wanees_os.log` in the project folder, so when something
misbehaves the parent/developer can simply share that one file.
"""

from datetime import datetime
from pathlib import Path

import os
import tempfile

_LOG_FILE = Path(__file__).parent.parent / "wanees_os.log"
if os.environ.get("WANEES_DB"):          # automated tests: keep the real log clean
    _LOG_FILE = Path(tempfile.gettempdir()) / "wanees_os_test.log"
_LEGACY_LOG = Path(__file__).parent.parent / "aria_os.log"
try:  # keep the pre-rename history in the same file
    if (_LEGACY_LOG.exists() and not _LOG_FILE.exists()
            and not os.environ.get("WANEES_DB")):
        _LEGACY_LOG.rename(_LOG_FILE)
except OSError:
    pass
_session_marked = False


def log(msg):
    """Print a diagnostic line and append it to wanees_os.log."""
    global _session_marked
    print(f"[WANEES-OS] {msg}", flush=True)
    try:
        with open(_LOG_FILE, "a", encoding="utf-8") as f:
            if not _session_marked:
                _session_marked = True
                f.write(f"\n===== Wanees OS session "
                        f"{datetime.now():%Y-%m-%d %H:%M:%S} =====\n")
            f.write(f"[{datetime.now():%H:%M:%S}] {msg}\n")
    except Exception:
        pass
