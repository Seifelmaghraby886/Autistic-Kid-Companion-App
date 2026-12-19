"""
Wanees Database Manager
SQLite-based persistent storage for all profiles, sessions, and logs.
"""

import sqlite3
import hashlib
import json
import os
import functools
import threading
import types
from datetime import datetime
from pathlib import Path


# WANEES_DB points the whole app at another database file — the automated
# tests use it so they never touch a real child's data.
DB_PATH = Path(os.environ.get("WANEES_DB") or Path(__file__).parent / "wanees.db")
_LEGACY_DB_PATH = Path(__file__).parent / "aria.db"


def _adopt_legacy_database():
    """One-time rename: the app used to be called ARIA and stored aria.db.

    The file is moved (never copied over an existing wanees.db), so every
    profile, log and memory carries over untouched.
    """
    if os.environ.get("WANEES_DB") or DB_PATH.exists() or not _LEGACY_DB_PATH.exists():
        return
    try:
        for suffix in ("", "-wal", "-shm", "-journal"):
            old = Path(str(_LEGACY_DB_PATH) + suffix)
            if old.exists():
                old.rename(str(DB_PATH) + suffix)
    except OSError as e:  # locked by another process — keep running on a copy
        import shutil
        shutil.copy2(_LEGACY_DB_PATH, DB_PATH)
        print(f"[db] legacy database copied instead of moved: {e}")


_adopt_legacy_database()


# Connections opened during the current db_manager call, per thread — lets
# _closes_leaked_connections release ones a failed write left open.
_tls = threading.local()


def get_connection():
    # timeout: wait for another writer instead of failing after 5 s — writes
    # to a Raspberry Pi SD card are slow and several threads log in parallel.
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    opened = getattr(_tls, "opened", None)
    if opened is not None:
        opened.append(conn)
    return conn


def _closes_leaked_connections(fn):
    """Roll back and close any connection fn leaves open.

    The functions below close their connection on success, but an exception
    between execute() and close() would keep the write lock held until the
    traceback is freed — and every other write then fails with
    "database is locked".
    """
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        outer = getattr(_tls, "opened", None)
        _tls.opened = []
        try:
            return fn(*args, **kwargs)
        finally:
            for conn in _tls.opened:
                try:
                    conn.rollback()
                except Exception:
                    pass
                try:
                    conn.close()
                except Exception:
                    pass
            _tls.opened = outer
    return wrapper


_PIN_ITERATIONS = 200_000


def hash_pin(pin: str) -> str:
    """Salted PBKDF2-SHA256: "pbkdf2$<iterations>$<salt hex>$<hash hex>".

    A 4-digit PIN has only 10 000 values, so the hash mostly protects
    against reuse of the same PIN elsewhere and against precomputed tables;
    the salt makes each stored PIN unique.
    """
    import os as _os
    salt = _os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), salt, _PIN_ITERATIONS)
    return f"pbkdf2${_PIN_ITERATIONS}${salt.hex()}${digest.hex()}"


def _pin_matches(stored: str, pin: str) -> bool:
    """Check a PIN against a stored hash (new salted format or the old
    unsalted SHA-256 one), in constant time."""
    import hmac
    stored = stored or ""
    if stored.startswith("pbkdf2$"):
        try:
            _, iters, salt_hex, hash_hex = stored.split("$")
            digest = hashlib.pbkdf2_hmac("sha256", str(pin).encode(),
                                         bytes.fromhex(salt_hex), int(iters))
            return hmac.compare_digest(digest.hex(), hash_hex)
        except Exception:
            return False
    legacy = hashlib.sha256(str(pin).encode()).hexdigest()
    return hmac.compare_digest(legacy, stored)


def init_database():
    """Create all tables if they don't exist."""
    conn = get_connection()
    # WAL: readers never block the writer and vice versa (persists in the file).
    conn.execute("PRAGMA journal_mode=WAL")
    c = conn.cursor()

    c.executescript("""
        CREATE TABLE IF NOT EXISTS parents (
            parent_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT NOT NULL,
            relationship TEXT DEFAULT 'parent',
            pin_hash     TEXT NOT NULL,
            email        TEXT,
            phone        TEXT,
            preferred_report_language TEXT DEFAULT 'en',
            emergency_contact TEXT,
            created_at   TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS children (
            child_id           INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_id          INTEGER REFERENCES parents(parent_id),
            name               TEXT NOT NULL,
            age                INTEGER,
            language           TEXT DEFAULT 'en',
            communication_level TEXT DEFAULT 'short_sentences',
            sensory_mode       TEXT DEFAULT 'calm',
            created_at         TEXT DEFAULT CURRENT_TIMESTAMP,
            last_active        TEXT
        );

        CREATE TABLE IF NOT EXISTS child_preferences (
            child_id        INTEGER PRIMARY KEY REFERENCES children(child_id),
            favorite_topics TEXT DEFAULT '[]',
            known_triggers  TEXT DEFAULT '[]',
            calming_methods TEXT DEFAULT '[]',
            preferred_games TEXT DEFAULT '[]',
            blocked_topics  TEXT DEFAULT '[]'
        );

        CREATE TABLE IF NOT EXISTS device_settings (
            child_id            INTEGER PRIMARY KEY REFERENCES children(child_id),
            microphone_id       INTEGER DEFAULT 0,
            microphone_name     TEXT DEFAULT 'Default',
            camera_id           INTEGER DEFAULT 0,
            camera_name         TEXT DEFAULT 'Default',
            camera_resolution   TEXT DEFAULT '640x480',
            mirror_camera       INTEGER DEFAULT 1,
            emotion_smoothing_seconds INTEGER DEFAULT 5
        );

        CREATE TABLE IF NOT EXISTS voice_settings (
            child_id    INTEGER PRIMARY KEY REFERENCES children(child_id),
            tts_engine  TEXT DEFAULT 'edge-tts',
            voice_name  TEXT DEFAULT 'en-US-JennyNeural',
            voice_style TEXT DEFAULT 'soft',
            speed       INTEGER DEFAULT -20,
            pitch       INTEGER DEFAULT -5,
            volume      REAL DEFAULT 0.8
        );

        CREATE TABLE IF NOT EXISTS sessions (
            session_id           INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id             INTEGER REFERENCES children(child_id),
            start_time           TEXT,
            end_time             TEXT,
            dominant_emotion     TEXT,
            comfort_mode_count   INTEGER DEFAULT 0,
            activities_completed TEXT DEFAULT '[]',
            session_summary      TEXT
        );

        CREATE TABLE IF NOT EXISTS emotion_logs (
            log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id    INTEGER REFERENCES children(child_id),
            timestamp   TEXT DEFAULT CURRENT_TIMESTAMP,
            source      TEXT,
            emotion     TEXT,
            confidence  REAL,
            action_taken TEXT
        );

        CREATE TABLE IF NOT EXISTS chat_logs (
            chat_id          INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id         INTEGER REFERENCES children(child_id),
            timestamp        TEXT DEFAULT CURRENT_TIMESTAMP,
            user_message     TEXT,
            wanees_reply       TEXT,
            detected_emotion TEXT,
            suggested_activity TEXT,
            comfort_mode     INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS ai_memory (
            child_id              INTEGER PRIMARY KEY REFERENCES children(child_id),
            memory_summary        TEXT DEFAULT '',
            favorite_interaction  TEXT DEFAULT '',
            last_topic            TEXT DEFAULT '',
            last_comfort_strategy TEXT DEFAULT '',
            updated_at            TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        );
    """)
    conn.commit()
    _run_migrations(conn)
    conn.close()


# ─── Schema migrations ───────────────────────────────────────────────────────
# Each entry runs once, in order; the applied count is stored in
# PRAGMA user_version so an existing robot upgrades in place on next boot.

def _m1_rename_reply_column(conn):
    """ARIA -> Wanees rename: chat_logs.aria_reply becomes wanees_reply."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(chat_logs)")]
    if "aria_reply" in cols and "wanees_reply" not in cols:
        conn.execute("ALTER TABLE chat_logs RENAME COLUMN aria_reply TO wanees_reply")


def _m2_robot_tables(conn):
    """Per-child robot preferences, AAC customisation, schedule, interaction log."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS robot_prefs (
            child_id INTEGER PRIMARY KEY REFERENCES children(child_id),
            data     TEXT DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS aac_custom_cards (
            card_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id INTEGER REFERENCES children(child_id),
            category TEXT NOT NULL,
            emoji    TEXT DEFAULT '⭐',
            label    TEXT NOT NULL,
            speech   TEXT DEFAULT '',
            position INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS aac_hidden_cards (
            child_id INTEGER REFERENCES children(child_id),
            card_key TEXT NOT NULL,
            PRIMARY KEY (child_id, card_key)
        );
        CREATE TABLE IF NOT EXISTS schedule_items (
            item_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id  INTEGER REFERENCES children(child_id),
            position  INTEGER DEFAULT 0,
            emoji     TEXT DEFAULT '⭐',
            label     TEXT NOT NULL,
            note      TEXT DEFAULT '',
            color     TEXT DEFAULT '#38B8B0',
            done_date TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS interaction_log (
            log_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id  INTEGER,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            kind      TEXT,
            detail    TEXT
        );
    """)


def _m3_default_voice(conn):
    """Profiles created before the rename stored the old automatic voice
    (a female voice per language). Clear exactly those automatic values so
    Wanees's own default voice applies; a voice a parent picked that differs
    from the old automatic one is kept."""
    conn.execute("UPDATE voice_settings SET voice_name='' WHERE voice_name IN "
                 "('en-US-JennyNeural', 'ar-EG-SalmaNeural', 'de-DE-KatjaNeural')")


def _m4_child_facts(conn):
    """Lasting things Wanees knows about a child (pet's name, a fear, ...)."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS child_facts (
            fact_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id   INTEGER NOT NULL REFERENCES children(child_id),
            fact       TEXT NOT NULL,
            source     TEXT DEFAULT 'wanees',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_seen  TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_child_facts_child ON child_facts(child_id);
    """)


def _m5_care_tables(conn):
    """Parent-entered profile answers, timed reminders, daily check-ins and
    end-of-day summaries."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS child_details (
            child_id INTEGER NOT NULL REFERENCES children(child_id),
            key      TEXT NOT NULL,
            value    TEXT NOT NULL,
            PRIMARY KEY (child_id, key)
        );
        CREATE TABLE IF NOT EXISTS reminders (
            reminder_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id          INTEGER NOT NULL REFERENCES children(child_id),
            title             TEXT NOT NULL,
            emoji             TEXT DEFAULT '⏰',
            due_at            TEXT NOT NULL,
            remind_before_min INTEGER DEFAULT 30,
            ask_after_min     INTEGER DEFAULT 60,
            repeat            TEXT DEFAULT 'none',
            reminded_at       TEXT,
            followed_up_at    TEXT,
            outcome           TEXT,
            created_at        TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_reminders_child ON reminders(child_id, due_at);
        CREATE TABLE IF NOT EXISTS checkins (
            checkin_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            child_id    INTEGER NOT NULL REFERENCES children(child_id),
            day         TEXT NOT NULL,
            kind        TEXT NOT NULL,
            question    TEXT,
            answer      TEXT,
            asked_at    TEXT,
            answered_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_checkins_child ON checkins(child_id, day);
        CREATE TABLE IF NOT EXISTS daily_summaries (
            child_id   INTEGER NOT NULL REFERENCES children(child_id),
            day        TEXT NOT NULL,
            text       TEXT NOT NULL,
            source     TEXT DEFAULT 'ai',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (child_id, day)
        );
    """)


def _m6_history_indexes(conn):
    """Indexes for the per-child history queries (chat / feelings by time)."""
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    if "chat_logs" in tables:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_logs_child_time "
                     "ON chat_logs(child_id, timestamp)")
    if "emotion_logs" in tables:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_emotion_logs_child_time "
                     "ON emotion_logs(child_id, timestamp)")


_MIGRATIONS = [_m1_rename_reply_column, _m2_robot_tables, _m3_default_voice,
               _m4_child_facts, _m5_care_tables, _m6_history_indexes]


def _run_migrations(conn):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for i, step in enumerate(_MIGRATIONS[version:], start=version + 1):
        step(conn)
        conn.execute(f"PRAGMA user_version = {i}")
        conn.commit()


# ─── Parents ────────────────────────────────────────────────────────────────

def create_parent(name, relationship, pin, email="", phone="",
                  report_lang="en", emergency_contact=""):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO parents (name, relationship, pin_hash, email, phone,
                             preferred_report_language, emergency_contact)
        VALUES (?,?,?,?,?,?,?)
    """, (name, relationship, hash_pin(pin), email, phone,
          report_lang, emergency_contact))
    conn.commit()
    pid = c.lastrowid
    conn.close()
    return pid


def verify_parent_pin(parent_id, pin):
    conn = get_connection()
    row = conn.execute(
        "SELECT pin_hash FROM parents WHERE parent_id=?", (parent_id,)
    ).fetchone()
    conn.close()
    if not row or not _pin_matches(row["pin_hash"], pin):
        return False
    if not (row["pin_hash"] or "").startswith("pbkdf2$"):
        # old unsalted hash: upgrade it now that the PIN is known to be right
        conn = get_connection()
        conn.execute("UPDATE parents SET pin_hash=? WHERE parent_id=?",
                     (hash_pin(pin), parent_id))
        conn.commit()
        conn.close()
    return True


def get_all_parents():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM parents ORDER BY created_at").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_parent(parent_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM parents WHERE parent_id=?", (parent_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_parent(parent_id, **kwargs):
    if not kwargs:
        return
    if "pin" in kwargs:
        kwargs["pin_hash"] = hash_pin(kwargs.pop("pin"))
    sets = ", ".join(f"{k}=?" for k in kwargs)
    vals = list(kwargs.values()) + [parent_id]
    conn = get_connection()
    conn.execute(f"UPDATE parents SET {sets} WHERE parent_id=?", vals)
    conn.commit()
    conn.close()


# ─── Children ───────────────────────────────────────────────────────────────

def create_child(parent_id, name, age, language="en",
                 communication_level="short_sentences", sensory_mode="calm"):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO children (parent_id, name, age, language,
                              communication_level, sensory_mode)
        VALUES (?,?,?,?,?,?)
    """, (parent_id, name, age, language, communication_level, sensory_mode))
    conn.commit()
    child_id = c.lastrowid

    # No per-child voice by default: Wanees's configured voice is used
    # (speech/tts_engine.default_voice) until a parent picks one in settings.
    default_voice = ""

    # Initialize related tables
    c.execute("INSERT OR IGNORE INTO child_preferences (child_id) VALUES (?)", (child_id,))
    c.execute("INSERT OR IGNORE INTO device_settings (child_id) VALUES (?)", (child_id,))
    c.execute("""INSERT OR IGNORE INTO voice_settings (child_id, voice_name)
                 VALUES (?, ?)""", (child_id, default_voice))
    c.execute("INSERT OR IGNORE INTO ai_memory (child_id) VALUES (?)", (child_id,))
    conn.commit()
    conn.close()
    return child_id


def get_children_for_parent(parent_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM children WHERE parent_id=? ORDER BY name", (parent_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_children():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM children ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_child(child_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM children WHERE child_id=?", (child_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_child(child_id, **kwargs):
    if not kwargs:
        return
    sets = ", ".join(f"{k}=?" for k in kwargs)
    vals = list(kwargs.values()) + [child_id]
    conn = get_connection()
    conn.execute(f"UPDATE children SET {sets} WHERE child_id=?", vals)
    conn.commit()
    conn.close()


def update_child_last_active(child_id):
    conn = get_connection()
    conn.execute(
        "UPDATE children SET last_active=? WHERE child_id=?",
        (datetime.now().isoformat(), child_id)
    )
    conn.commit()
    conn.close()


def clear_child_history(child_id):
    """Erase activity-only data for a child (logs + sessions).

    Keeps the profile, preferences, device/voice settings, and AI memory.
    Use this when a parent wants a 'fresh start' without losing setup.
    """
    conn = get_connection()
    for tbl in ("emotion_logs", "chat_logs", "sessions", "interaction_log"):
        conn.execute(f"DELETE FROM {tbl} WHERE child_id=?", (child_id,))
    conn.commit()
    conn.close()


def delete_child(child_id):
    """Fully delete a child profile and every row referencing it.

    Wipes: child row + preferences + device_settings + voice_settings +
    ai_memory + sessions + emotion_logs + chat_logs. Runs in a single
    transaction. If the deleted child was the active one in
    `settings.active_child_id`, that setting is cleared so the home
    screen falls back to the picker.

    Returns True on success, False on any error (caller may surface a toast).
    """
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        # Order matters less because PRAGMA foreign_keys = ON would cascade
        # for ON DELETE CASCADE FKs — but the schema declares plain
        # REFERENCES, so we explicitly clean every child-scoped table.
        for tbl in (
            "emotion_logs", "chat_logs", "sessions",
            "child_preferences", "device_settings",
            "voice_settings", "ai_memory",
            "robot_prefs", "aac_custom_cards", "aac_hidden_cards",
            "schedule_items", "interaction_log", "child_facts",
            "child_details", "reminders", "checkins", "daily_summaries",
        ):
            conn.execute(f"DELETE FROM {tbl} WHERE child_id=?", (child_id,))
        conn.execute("DELETE FROM children WHERE child_id=?", (child_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        conn.close()
        return False
    conn.close()

    # If this was the active child, clear the pointer so the app
    # falls back to the welcome picker on next boot.
    try:
        active = get_setting("active_child_id")
        if active and int(active) == int(child_id):
            set_setting("active_child_id", None)
    except Exception:
        pass
    return True


def get_child_preferences(child_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM child_preferences WHERE child_id=?", (child_id,)
    ).fetchone()
    conn.close()
    if row:
        d = dict(row)
        for k in ["favorite_topics", "known_triggers", "calming_methods",
                  "preferred_games", "blocked_topics"]:
            try:
                d[k] = json.loads(d[k])
            except Exception:
                d[k] = []
        return d
    return {}


def update_child_preferences(child_id, **kwargs):
    for k, v in kwargs.items():
        if isinstance(v, list):
            kwargs[k] = json.dumps(v)
    sets = ", ".join(f"{k}=?" for k in kwargs)
    vals = list(kwargs.values()) + [child_id]
    conn = get_connection()
    conn.execute(
        f"INSERT OR IGNORE INTO child_preferences (child_id) VALUES (?)", (child_id,)
    )
    conn.execute(
        f"UPDATE child_preferences SET {sets} WHERE child_id=?", vals
    )
    conn.commit()
    conn.close()


# ─── Device & Voice Settings ─────────────────────────────────────────────────

def get_device_settings(child_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM device_settings WHERE child_id=?", (child_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else {}


def update_device_settings(child_id, **kwargs):
    sets = ", ".join(f"{k}=?" for k in kwargs)
    vals = list(kwargs.values()) + [child_id]
    conn = get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO device_settings (child_id) VALUES (?)", (child_id,)
    )
    conn.execute(f"UPDATE device_settings SET {sets} WHERE child_id=?", vals)
    conn.commit()
    conn.close()


def get_voice_settings(child_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM voice_settings WHERE child_id=?", (child_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else {}


def update_voice_settings(child_id, **kwargs):
    sets = ", ".join(f"{k}=?" for k in kwargs)
    vals = list(kwargs.values()) + [child_id]
    conn = get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO voice_settings (child_id) VALUES (?)", (child_id,)
    )
    conn.execute(f"UPDATE voice_settings SET {sets} WHERE child_id=?", vals)
    conn.commit()
    conn.close()


# ─── Sessions ────────────────────────────────────────────────────────────────

def start_session(child_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO sessions (child_id, start_time) VALUES (?,?)",
        (child_id, datetime.now().isoformat())
    )
    conn.commit()
    sid = c.lastrowid
    conn.close()
    return sid


def end_session(session_id, dominant_emotion="neutral",
                comfort_count=0, activities=None, summary=""):
    conn = get_connection()
    conn.execute("""
        UPDATE sessions SET end_time=?, dominant_emotion=?,
        comfort_mode_count=?, activities_completed=?, session_summary=?
        WHERE session_id=?
    """, (
        datetime.now().isoformat(), dominant_emotion, comfort_count,
        json.dumps(activities or []), summary, session_id
    ))
    conn.commit()
    conn.close()


def get_sessions_for_child(child_id, limit=50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM sessions WHERE child_id=? ORDER BY start_time DESC LIMIT ?",
        (child_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Emotion Logs ────────────────────────────────────────────────────────────

def log_emotion(child_id, emotion, confidence, source="camera", action="none"):
    conn = get_connection()
    conn.execute("""
        INSERT INTO emotion_logs (child_id, timestamp, source, emotion, confidence, action_taken)
        VALUES (?,?,?,?,?,?)
    """, (child_id, datetime.now().isoformat(), source, emotion, confidence, action))
    conn.commit()
    conn.close()


def get_emotion_logs(child_id, limit=100):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM emotion_logs WHERE child_id=? ORDER BY timestamp DESC LIMIT ?",
        (child_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_today_emotion_summary(child_id):
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    rows = conn.execute(
        "SELECT emotion, COUNT(*) as cnt FROM emotion_logs "
        "WHERE child_id=? AND timestamp LIKE ? GROUP BY emotion",
        (child_id, f"{today}%")
    ).fetchall()
    conn.close()
    return {r["emotion"]: r["cnt"] for r in rows}


# ─── Chat Logs ───────────────────────────────────────────────────────────────

def log_chat(child_id, user_msg, wanees_reply, detected_emotion="neutral",
             suggested_activity="none", comfort_mode=False):
    conn = get_connection()
    conn.execute("""
        INSERT INTO chat_logs (child_id, timestamp, user_message, wanees_reply,
                               detected_emotion, suggested_activity, comfort_mode)
        VALUES (?,?,?,?,?,?,?)
    """, (child_id, datetime.now().isoformat(), user_msg, wanees_reply,
          detected_emotion, suggested_activity, int(comfort_mode)))
    conn.commit()
    conn.close()


def get_chat_logs(child_id, limit=50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM chat_logs WHERE child_id=? ORDER BY timestamp DESC LIMIT ?",
        (child_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── AI Memory ───────────────────────────────────────────────────────────────

def get_ai_memory(child_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM ai_memory WHERE child_id=?", (child_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else {}


def update_ai_memory(child_id, **kwargs):
    kwargs["updated_at"] = datetime.now().isoformat()
    sets = ", ".join(f"{k}=?" for k in kwargs)
    vals = list(kwargs.values()) + [child_id]
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO ai_memory (child_id) VALUES (?)", (child_id,)
        )
        conn.execute(f"UPDATE ai_memory SET {sets} WHERE child_id=?", vals)
        conn.commit()
    finally:
        # a failed write (e.g. unknown child_id) must not leave the DB locked
        conn.close()


# ─── App Settings ─────────────────────────────────────────────────────────────

def get_setting(key, default=None):
    conn = get_connection()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    if row:
        try:
            return json.loads(row["value"])
        except Exception:
            return row["value"]
    return default


def set_setting(key, value):
    conn = get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)",
        (key, json.dumps(value))
    )
    conn.commit()
    conn.close()


# ─── Robot preferences (per child: sensory, audio, privacy) ──────────────────

DEFAULT_ROBOT_PREFS = {
    # audio — 0..1; the master value is a hard ceiling for every channel
    "master_volume": 0.7, "speech_volume": 0.9, "music_volume": 0.35,
    "sfx_volume": 0.4, "music_enabled": True, "sfx_enabled": True,
    # sensory
    "animation_level": "normal",      # off | low | normal
    "interaction_speed": "normal",    # slow | normal
    "expressive_voice": True,         # voice follows the mood (livelier when happy)
    # privacy — OFF until a parent agrees on the consent screen
    # (ui/consent_dialog.py); nothing listens, watches, leaves the robot or
    # is remembered before that.
    "microphone_enabled": False, "hands_free_listening": True,
    "camera_enabled": False, "emotion_observation": False,
    "cloud_ai_enabled": False, "cloud_vision_enabled": False,
    "remember_conversations": False,
    "memory_retention_days": 30,
    "guardian_consent": "",           # ISO time the parent agreed ("" = not yet)
    "consent_version": 0,
    # daily companionship — Wanees starts these conversations himself
    "checkins_enabled": True,
    "morning_checkin": "08:00",       # "What will you do today?" (window: 4 h)
    "evening_checkin": "17:30",       # "How was your day?"       (window: 4 h)
    "listen_pause_seconds": 1.7,
    "daily_summary_time": "20:30",    # parent summary is written after this
    "summary_language": "auto",       # auto (= child's) | en | ar | de
}


def get_robot_prefs(child_id):
    """Per-child robot preferences merged over the defaults."""
    prefs = dict(DEFAULT_ROBOT_PREFS)
    if child_id is None:
        return prefs
    conn = get_connection()
    row = conn.execute("SELECT data FROM robot_prefs WHERE child_id=?",
                       (child_id,)).fetchone()
    conn.close()
    if row:
        try:
            prefs.update(json.loads(row["data"] or "{}"))
        except Exception:
            pass
    return prefs


def update_robot_prefs(child_id, **kwargs):
    prefs = get_robot_prefs(child_id)
    prefs.update({k: v for k, v in kwargs.items() if k in DEFAULT_ROBOT_PREFS})
    conn = get_connection()
    conn.execute("INSERT OR REPLACE INTO robot_prefs (child_id, data) VALUES (?,?)",
                 (child_id, json.dumps(prefs)))
    conn.commit()
    conn.close()
    return prefs


# ─── AAC customisation ───────────────────────────────────────────────────────

def list_custom_aac_cards(child_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM aac_custom_cards WHERE child_id=? ORDER BY position, card_id",
        (child_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_custom_aac_card(child_id, category, label, emoji="⭐", speech=""):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO aac_custom_cards (child_id, category, emoji, label, speech) "
        "VALUES (?,?,?,?,?)", (child_id, category, emoji, label.strip(), speech.strip()))
    conn.commit()
    card_id = cur.lastrowid
    conn.close()
    return card_id


def delete_custom_aac_card(card_id):
    conn = get_connection()
    conn.execute("DELETE FROM aac_custom_cards WHERE card_id=?", (card_id,))
    conn.commit()
    conn.close()


def get_hidden_aac_cards(child_id):
    conn = get_connection()
    rows = conn.execute("SELECT card_key FROM aac_hidden_cards WHERE child_id=?",
                        (child_id,)).fetchall()
    conn.close()
    return {r["card_key"] for r in rows}


def set_aac_card_hidden(child_id, card_key, hidden):
    conn = get_connection()
    if hidden:
        conn.execute("INSERT OR IGNORE INTO aac_hidden_cards (child_id, card_key) "
                     "VALUES (?,?)", (child_id, card_key))
    else:
        conn.execute("DELETE FROM aac_hidden_cards WHERE child_id=? AND card_key=?",
                     (child_id, card_key))
    conn.commit()
    conn.close()


# ─── Visual schedule ─────────────────────────────────────────────────────────

def get_schedule(child_id):
    """The child's routine, in order. `done` is true only for today's ticks."""
    today = datetime.now().date().isoformat()
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM schedule_items WHERE child_id=? ORDER BY position, item_id",
        (child_id,)).fetchall()
    conn.close()
    items = []
    for r in rows:
        d = dict(r)
        d["done"] = d.get("done_date") == today
        items.append(d)
    return items


def add_schedule_item(child_id, label, emoji="⭐", note="", color="#38B8B0"):
    conn = get_connection()
    pos = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM schedule_items "
                       "WHERE child_id=?", (child_id,)).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO schedule_items (child_id, position, emoji, label, note, color) "
        "VALUES (?,?,?,?,?,?)", (child_id, pos, emoji, label.strip(), note, color))
    conn.commit()
    item_id = cur.lastrowid
    conn.close()
    return item_id


def delete_schedule_item(item_id):
    conn = get_connection()
    conn.execute("DELETE FROM schedule_items WHERE item_id=?", (item_id,))
    conn.commit()
    conn.close()


def move_schedule_item(item_id, delta):
    """Move an item up (-1) or down (+1) within its child's routine."""
    conn = get_connection()
    row = conn.execute("SELECT child_id FROM schedule_items WHERE item_id=?",
                       (item_id,)).fetchone()
    if row:
        ids = [r[0] for r in conn.execute(
            "SELECT item_id FROM schedule_items WHERE child_id=? "
            "ORDER BY position, item_id", (row["child_id"],))]
        i = ids.index(item_id)
        j = max(0, min(len(ids) - 1, i + delta))
        ids[i], ids[j] = ids[j], ids[i]
        for pos, iid in enumerate(ids):
            conn.execute("UPDATE schedule_items SET position=? WHERE item_id=?",
                         (pos, iid))
        conn.commit()
    conn.close()


def set_schedule_done(item_id, done):
    conn = get_connection()
    conn.execute("UPDATE schedule_items SET done_date=? WHERE item_id=?",
                 (datetime.now().date().isoformat() if done else "", item_id))
    conn.commit()
    conn.close()


# ─── Interaction log (parent-visible history of what the child chose) ────────

def log_interaction(child_id, kind, detail=""):
    conn = get_connection()
    conn.execute("INSERT INTO interaction_log (child_id, timestamp, kind, detail) "
                 "VALUES (?,?,?,?)",
                 (child_id, datetime.now().isoformat(), kind, str(detail)[:300]))
    conn.commit()
    conn.close()


def get_interactions(child_id, limit=100):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM interaction_log WHERE child_id=? ORDER BY log_id DESC LIMIT ?",
        (child_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def backup_database(dest_dir=None) -> str:
    """Consistent copy of the live database (SQLite online backup API, safe
    while the app is running). Returns the path of the copy."""
    from datetime import datetime as _dt
    dest_dir = Path(dest_dir or DB_PATH.parent / "backups")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"wanees_{_dt.now().strftime('%Y%m%d_%H%M%S')}.db"
    src = get_connection()
    try:
        out = sqlite3.connect(str(dest))
        try:
            src.backup(out)
        finally:
            out.close()
    finally:
        src.close()
    return str(dest)


def purge_old_history(child_id, days):
    """Data retention: drop chat / emotion / interaction rows older than `days`."""
    from datetime import timedelta
    cutoff = (datetime.now() - timedelta(days=int(days))).isoformat()
    conn = get_connection()
    n = 0
    for table in ("chat_logs", "emotion_logs", "interaction_log"):
        n += conn.execute(f"DELETE FROM {table} WHERE child_id=? AND timestamp<?",
                          (child_id, cutoff)).rowcount
    conn.commit()
    conn.close()
    return n


# ─── Lasting facts about a child ─────────────────────────────────────────────
# Chat history is kept for a limited number of days and only the last few
# exchanges are replayed to the AI. Facts are the small set of things worth
# knowing next month: a pet's name, a favourite food, something frightening.
# A parent can read, add and delete every one of them.

MAX_CHILD_FACTS = 40
MAX_FACT_LENGTH = 140


def _fact_key(text):
    """Comparison form: no punctuation/diacritics, unified Arabic letters."""
    import re
    t = re.sub(r"[\u064B-\u0652\u0640]", "", str(text).lower())
    t = (t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
          .replace("ى", "ي").replace("ة", "ه"))
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split())


def get_child_facts(child_id, limit=None):
    """Facts, most recently confirmed first."""
    conn = get_connection()
    sql = "SELECT * FROM child_facts WHERE child_id=? ORDER BY last_seen DESC, fact_id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    rows = [dict(r) for r in conn.execute(sql, (child_id,))]
    conn.close()
    return rows


def add_child_fact(child_id, fact, source="wanees"):
    """Remember one fact. Returns its id, or None if it was empty.

    A fact that says the same thing as a stored one only refreshes that one
    (the longer wording wins). The list is capped: the facts Wanees noted
    longest ago are dropped first; facts a parent typed are never dropped.
    """
    fact = " ".join(str(fact or "").split())[:MAX_FACT_LENGTH].strip(" .،")
    key = _fact_key(fact)
    if len(key) < 3:
        return None
    words = set(key.split())
    now = datetime.now().isoformat()
    conn = get_connection()
    rows = conn.execute("SELECT fact_id, fact FROM child_facts WHERE child_id=?",
                        (child_id,)).fetchall()
    for r in rows:
        # Same words (in any order), or one sentence wholly inside the other.
        # Deliberately strict: "likes cats" and "likes cars" are two facts.
        other_words = set(_fact_key(r["fact"]).split())
        same = words <= other_words or other_words <= words
        if same:
            keep = fact if len(fact) > len(r["fact"]) else r["fact"]
            conn.execute("UPDATE child_facts SET fact=?, last_seen=? WHERE fact_id=?",
                         (keep, now, r["fact_id"]))
            conn.commit()
            conn.close()
            return r["fact_id"]
    cur = conn.execute(
        "INSERT INTO child_facts (child_id, fact, source, created_at, last_seen) "
        "VALUES (?,?,?,?,?)", (child_id, fact, source, now, now))
    fact_id = cur.lastrowid
    extra = len(rows) + 1 - MAX_CHILD_FACTS
    if extra > 0:
        conn.execute(
            "DELETE FROM child_facts WHERE fact_id IN (SELECT fact_id FROM child_facts "
            "WHERE child_id=? AND source!='parent' AND fact_id!=? "
            "ORDER BY last_seen ASC, fact_id ASC LIMIT ?)", (child_id, fact_id, extra))
    conn.commit()
    conn.close()
    return fact_id


def delete_child_fact(fact_id):
    conn = get_connection()
    conn.execute("DELETE FROM child_facts WHERE fact_id=?", (fact_id,))
    conn.commit()
    conn.close()


def clear_child_facts(child_id):
    conn = get_connection()
    n = conn.execute("DELETE FROM child_facts WHERE child_id=?", (child_id,)).rowcount
    conn.commit()
    conn.close()
    return n


# ─── Parent's answers about the child ───────────────────────────────────────

def get_child_details(child_id):
    """{question_key: answer} for everything the parent filled in."""
    conn = get_connection()
    rows = conn.execute("SELECT key, value FROM child_details WHERE child_id=?",
                        (child_id,)).fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def set_child_details(child_id, answers):
    """Save answers; an empty answer removes that key."""
    conn = get_connection()
    for key, value in answers.items():
        value = (value or "").strip()
        if value:
            conn.execute("INSERT OR REPLACE INTO child_details (child_id, key, value) "
                         "VALUES (?,?,?)", (child_id, key, value))
        else:
            conn.execute("DELETE FROM child_details WHERE child_id=? AND key=?",
                         (child_id, key))
    conn.commit()
    conn.close()


# ─── Reminders (appointments, events) ───────────────────────────────────────

def add_reminder(child_id, title, due_at, emoji="⏰", remind_before_min=30,
                 ask_after_min=60, repeat="none"):
    """due_at: local datetime or ISO string 'YYYY-MM-DDTHH:MM'."""
    if isinstance(due_at, datetime):
        due_at = due_at.isoformat(timespec="minutes")
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO reminders (child_id, title, emoji, due_at, remind_before_min, "
        "ask_after_min, repeat) VALUES (?,?,?,?,?,?,?)",
        (child_id, title.strip(), emoji or "⏰", due_at, int(remind_before_min),
         int(ask_after_min), repeat))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid


def get_reminder(reminder_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM reminders WHERE reminder_id=?",
                       (reminder_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def list_reminders(child_id, since=None):
    """Reminders ordered by time; `since` (ISO) drops older ones."""
    conn = get_connection()
    if since:
        rows = conn.execute("SELECT * FROM reminders WHERE child_id=? AND due_at>=? "
                            "ORDER BY due_at", (child_id, since)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM reminders WHERE child_id=? ORDER BY due_at",
                            (child_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_reminder(reminder_id, **fields):
    allowed = {"title", "emoji", "due_at", "remind_before_min", "ask_after_min",
               "repeat", "reminded_at", "followed_up_at", "outcome"}
    fields = {k: v for k, v in fields.items() if k in allowed}
    if not fields:
        return
    sets = ", ".join(f"{k}=?" for k in fields)
    conn = get_connection()
    conn.execute(f"UPDATE reminders SET {sets} WHERE reminder_id=?",
                 list(fields.values()) + [reminder_id])
    conn.commit()
    conn.close()


def delete_reminder(reminder_id):
    conn = get_connection()
    conn.execute("DELETE FROM reminders WHERE reminder_id=?", (reminder_id,))
    conn.commit()
    conn.close()


# ─── Daily check-ins ────────────────────────────────────────────────────────

def add_checkin(child_id, kind, question, day=None):
    day = day or datetime.now().date().isoformat()
    conn = get_connection()
    cur = conn.execute("INSERT INTO checkins (child_id, day, kind, question, asked_at) "
                       "VALUES (?,?,?,?,?)",
                       (child_id, day, kind, question, datetime.now().isoformat()))
    conn.commit()
    cid = cur.lastrowid
    conn.close()
    return cid


def answer_checkin(checkin_id, answer):
    conn = get_connection()
    conn.execute("UPDATE checkins SET answer=?, answered_at=? WHERE checkin_id=?",
                 (answer, datetime.now().isoformat(), checkin_id))
    conn.commit()
    conn.close()


def get_checkins(child_id, day):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM checkins WHERE child_id=? AND day=? "
                        "ORDER BY asked_at", (child_id, day)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── End-of-day summaries for parents ───────────────────────────────────────

def save_daily_summary(child_id, day, text, source="ai"):
    conn = get_connection()
    conn.execute("INSERT OR REPLACE INTO daily_summaries (child_id, day, text, source, "
                 "created_at) VALUES (?,?,?,?,?)",
                 (child_id, day, text, source, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def get_daily_summary(child_id, day):
    conn = get_connection()
    row = conn.execute("SELECT * FROM daily_summaries WHERE child_id=? AND day=?",
                       (child_id, day)).fetchone()
    conn.close()
    return dict(row) if row else None


def list_daily_summaries(child_id, limit=30):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM daily_summaries WHERE child_id=? "
                        "ORDER BY day DESC LIMIT ?", (child_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_day_activity(child_id, day):
    """Everything logged for a child on one day (ISO date) — the raw material
    for the parent summary."""
    like = f"{day}%"
    conn = get_connection()
    chats = conn.execute("SELECT timestamp, user_message, wanees_reply, detected_emotion "
                         "FROM chat_logs WHERE child_id=? AND timestamp LIKE ? "
                         "ORDER BY timestamp", (child_id, like)).fetchall()
    emotions = conn.execute("SELECT timestamp, emotion, confidence, source "
                            "FROM emotion_logs WHERE child_id=? AND timestamp LIKE ? "
                            "ORDER BY timestamp", (child_id, like)).fetchall()
    events = conn.execute("SELECT timestamp, kind, detail FROM interaction_log "
                          "WHERE child_id=? AND timestamp LIKE ? ORDER BY timestamp",
                          (child_id, like)).fetchall()
    reminders = conn.execute("SELECT * FROM reminders WHERE child_id=? AND due_at LIKE ? "
                             "ORDER BY due_at", (child_id, like)).fetchall()
    conn.close()
    return {
        "chats": [dict(r) for r in chats],
        "emotions": [dict(r) for r in emotions],
        "events": [dict(r) for r in events],
        "reminders": [dict(r) for r in reminders],
        "checkins": get_checkins(child_id, day),
    }


# Every public function gets the leaked-connection guard. get_connection is
# excluded: its caller owns the connection it returns.
for _name, _obj in list(globals().items()):
    if (isinstance(_obj, types.FunctionType) and _obj.__module__ == __name__
            and _name not in ("get_connection", "hash_pin", "_pin_matches",
                              "_closes_leaked_connections",
                              "_adopt_legacy_database", "_run_migrations",
                              "_m1_rename_reply_column", "_m2_robot_tables",
                              "_m3_default_voice", "_m4_child_facts",
                              "_m5_care_tables", "_m6_history_indexes",
                              "_fact_key")):
        globals()[_name] = _closes_leaked_connections(_obj)

# Initialize on import
init_database()
