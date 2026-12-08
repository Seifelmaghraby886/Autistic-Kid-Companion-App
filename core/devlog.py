"""
Wanees developer log — catches everything the app says, as it happens.

install() is called first thing at start-up. From then on it records:
  * every print() and every log() line (stdout / stderr are teed, so the
    terminal still shows everything as before),
  * every unhandled error with its full traceback — main thread, background
    threads, and errors Python could not raise ("unraisable"),
  * Qt's own warnings and errors,
  * the standard `logging` module.

Entries live in a ring buffer (last 20 000) that the dev console reads; any
thread may add to it. Nothing here touches the UI, so it is safe to call from
the speech, AI and camera threads.
"""
import collections
import logging
import re
import sys
import threading
import time
import traceback

MAX_ENTRIES = 20000

# kind: error | warning | event (Wanees's own log() steps) | print | qt
_lock = threading.Lock()
_entries = collections.deque(maxlen=MAX_ENTRIES)
_seq = 0
_counts = collections.Counter()
_repeats = {}                       # repeated warning text -> times seen
_installed = False
_quiet = threading.local()          # set while a hook prints its own copy

_ERR_RE = re.compile(r"\b(error|exception|traceback|failed|fail|crash|fatal|errno)\b", re.I)
_WARN_RE = re.compile(r"\b(warn|warning|deprecat|refused|rate-limited|timeout|timed out|"
                      r"skipped|unavailable|fallback|falling back)\b", re.I)


class Entry:
    __slots__ = ("seq", "t", "kind", "text", "thread")

    def __init__(self, seq, t, kind, text, thread):
        self.seq, self.t, self.kind, self.text, self.thread = seq, t, kind, text, thread


def classify(text: str, default="print") -> str:
    if _ERR_RE.search(text):
        return "error"
    if _WARN_RE.search(text):
        return "warning"
    return default


def push(kind: str, text: str):
    """Add one entry (any thread)."""
    global _seq
    text = (text or "").rstrip("\n")
    if not text.strip():
        return
    with _lock:
        # the same warning again and again (e.g. a Qt plugin notice) is shown
        # once; the counter still counts every time
        if kind in ("warning", "qt") and _entries and _entries[-1].text == text:
            _repeats[text] = _repeats.get(text, 1) + 1
            return
        for e in list(_entries)[-30:]:
            if e.text == text and kind in ("warning", "qt") and time.time() - e.t < 60:
                _repeats[text] = _repeats.get(text, 1) + 1
                return
        _seq += 1
        _entries.append(Entry(_seq, time.time(), kind, text, threading.current_thread().name))
        _counts[kind] += 1


def since(seq: int):
    """Entries newer than `seq` (oldest first)."""
    with _lock:
        if not _entries or _entries[-1].seq <= seq:
            return []
        return [e for e in _entries if e.seq > seq]


def counts() -> dict:
    with _lock:
        return dict(_counts)


def clear():
    with _lock:
        _entries.clear()
        _counts.clear()
        _repeats.clear()


# ── stdout / stderr tee ─────────────────────────────────────────────
class _Tee:
    def __init__(self, original, is_err):
        self._orig = original
        self._is_err = is_err
        self._buf = threading.local()

    def write(self, s):
        try:
            if self._orig is not None:
                self._orig.write(s)
        except Exception:
            pass
        if getattr(_quiet, "on", False):
            return len(s) if isinstance(s, str) else 0
        try:
            buf = getattr(self._buf, "text", "") + s
            *lines, rest = buf.split("\n")
            self._buf.text = rest
            for line in lines:
                self._record(line)
        except Exception:
            pass
        return len(s) if isinstance(s, str) else 0

    def _record(self, line):
        if not line.strip():
            return
        if line.startswith("[WANEES-OS] "):
            body = line[len("[WANEES-OS] "):]
            push(classify(body, "event"), body)
        else:
            kind = classify(line, "warning" if self._is_err else "print")
            push(kind, line)

    def flush(self):
        try:
            if self._orig is not None:
                self._orig.flush()
        except Exception:
            pass

    def __getattr__(self, name):          # isatty, encoding, fileno, ...
        return getattr(self._orig, name)


# ── error hooks ─────────────────────────────────────────────────────
def _format(exc_type, exc, tb):
    return "".join(traceback.format_exception(exc_type, exc, tb)).rstrip()


def _wrap_excepthook(prev):
    def hook(exc_type, exc, tb):
        push("error", "UNHANDLED ERROR (main thread)\n" + _format(exc_type, exc, tb))
        _quiet.on = True
        try:
            prev(exc_type, exc, tb)
        finally:
            _quiet.on = False
    return hook


def _thread_hook(args):
    if args.exc_type is SystemExit:
        return
    name = args.thread.name if args.thread else "?"
    push("error", f"UNHANDLED ERROR in thread {name}\n"
                  + _format(args.exc_type, args.exc_value, args.exc_traceback))
    _quiet.on = True
    try:
        _prev_thread_hook(args)
    finally:
        _quiet.on = False


def _unraisable_hook(u):
    push("error", f"IGNORED ERROR in {getattr(u, 'object', '?')!r}\n"
                  + _format(u.exc_type, u.exc_value, u.exc_traceback))


class _LoggingHandler(logging.Handler):
    def emit(self, record):
        try:
            kind = ("error" if record.levelno >= logging.ERROR
                    else "warning" if record.levelno >= logging.WARNING else "print")
            text = f"{record.name}: {record.getMessage()}"
            if record.exc_info:
                text += "\n" + _format(*record.exc_info)
            push(kind, text)
        except Exception:
            pass


_prev_thread_hook = threading.excepthook


def install_qt_handler():
    """Catch Qt's own warnings (call after PySide6 is importable)."""
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler

        def qt_handler(mode, context, message):
            kind = {QtMsgType.QtWarningMsg: "warning", QtMsgType.QtCriticalMsg: "error",
                    QtMsgType.QtFatalMsg: "error"}.get(mode, "qt")
            push(kind if kind != "qt" else "qt", f"Qt: {message}")
            _quiet.on = True
            try:
                sys.__stderr__.write(f"Qt: {message}\n")
            except Exception:
                pass
            finally:
                _quiet.on = False

        qInstallMessageHandler(qt_handler)
    except Exception:
        pass


def install():
    """Start recording (idempotent)."""
    global _installed, _prev_thread_hook
    if _installed:
        return
    _installed = True
    sys.stdout = _Tee(sys.stdout, False)
    sys.stderr = _Tee(sys.stderr, True)
    sys.excepthook = _wrap_excepthook(sys.excepthook)
    _prev_thread_hook = threading.excepthook
    threading.excepthook = _thread_hook
    sys.unraisablehook = _unraisable_hook
    logging.getLogger().addHandler(_LoggingHandler())
    install_qt_handler()
    push("event", "dev log recording started")


def rewrap_excepthook():
    """Call after other code replaced sys.excepthook, to keep recording it."""
    if _installed and not getattr(sys.excepthook, "_devlog", False):
        sys.excepthook = _wrap_excepthook(sys.excepthook)
        sys.excepthook._devlog = True
