"""
Wanees — central audio manager.

Every sound the robot makes goes through this one object, so there is one
place that decides how loud, whether it may play at all, and what gives way
to what:

    speech    Wanees's voice (pygame.mixer.music, driven by speech/tts_engine)
    ambient   calming music / soundscapes   (reserved mixer channel 0)
    sfx       short, soft game feedback     (reserved mixer channel 1)

Rules it enforces
  * Nothing is ever louder than the parent's master volume.
  * Speech has priority: ambient sound ducks under it and sound effects are
    dropped while Wanees talks, so speech stays understandable.
  * Music and sound effects can be switched off independently, per child.
  * Quiet mode silences music and effects completely.
  * `stop_all()` silences everything immediately.

Sound effects are synthesised (soft sine tones with fade-in/out), so there
are no asset files to go missing and nothing can clip or click.
"""

import threading

import numpy as np

from core.log import log

SAMPLE_RATE = 44100
DUCK_FACTOR = 0.25          # ambient level while Wanees is speaking
SFX_PEAK = 0.30             # synthesised effects never exceed 30 % full scale

# name -> [(frequency Hz, seconds), ...]  — deliberately gentle, low-pitched
_SFX_NOTES = {
    "tap":       [(520, 0.07)],
    "start":     [(392, 0.12), (523, 0.16)],
    "correct":   [(523, 0.11), (659, 0.16)],
    "try_again": [(330, 0.16)],
    "complete":  [(392, 0.13), (523, 0.13), (659, 0.13), (784, 0.24)],
}


def _tone(freq, seconds, peak=SFX_PEAK):
    n = int(SAMPLE_RATE * seconds)
    t = np.arange(n) / SAMPLE_RATE
    wave = np.sin(2 * np.pi * freq * t)
    fade = min(n // 2, int(SAMPLE_RATE * 0.02))          # 20 ms fades: no clicks
    env = np.ones(n)
    env[:fade] = np.linspace(0, 1, fade)
    env[-fade:] = np.linspace(1, 0, fade)
    return wave * env * peak


def synth_sfx(name) -> np.ndarray:
    """int16 stereo array for a named effect (public so tests can inspect it)."""
    notes = _SFX_NOTES[name]
    mono = np.concatenate([_tone(f, s) for f, s in notes])
    pcm = (mono * 32767).astype(np.int16)
    return np.ascontiguousarray(np.column_stack([pcm, pcm]))


class AudioManager:
    def __init__(self):
        self._lock = threading.RLock()
        self._ambient_play = 0          # counts ambient sounds started
        self._ready = False
        self._device = None            # None = system default output
        self._prefs = {}
        self._child_id = None
        self._quiet = False
        self._speaking = 0
        self._ambient_gain = 1.0       # what the ambient source asked for
        self._sfx_cache = {}
        self.last_error = ""
        self.load_prefs(None)

    # ── setup ────────────────────────────────────────────────────────
    def ensure_ready(self) -> bool:
        """Initialise the mixer once. Safe to call from any thread."""
        with self._lock:
            if self._ready:
                return True
            try:
                import pygame
                if not pygame.mixer.get_init():
                    kwargs = dict(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=1024)
                    if self._device:
                        kwargs["devicename"] = self._device
                    pygame.mixer.init(**kwargs)
                pygame.mixer.set_num_channels(8)
                pygame.mixer.set_reserved(2)
                self._ready = True
                self.last_error = ""
            except Exception as e:
                self.last_error = str(e)
                log(f"audio: mixer unavailable — {e}")
            return self._ready

    def load_prefs(self, child_id):
        """Apply a child's sound preferences (called when the child changes)."""
        try:
            import database.db_manager as db
            self._prefs = db.get_robot_prefs(child_id)
        except Exception:
            self._prefs = {"master_volume": 0.7, "speech_volume": 0.9,
                           "music_volume": 0.35, "sfx_volume": 0.4,
                           "music_enabled": True, "sfx_enabled": True}
        self._child_id = child_id
        self._apply_ambient_volume()

    # ── levels ───────────────────────────────────────────────────────
    def _level(self, key, default):
        try:
            return max(0.0, min(1.0, float(self._prefs.get(key, default))))
        except (TypeError, ValueError):
            return default

    def master(self) -> float:
        return self._level("master_volume", 0.7)

    def speech_volume(self) -> float:
        return self.master() * self._level("speech_volume", 0.9)

    def ambient_volume(self) -> float:
        if self._quiet or not self._prefs.get("music_enabled", True):
            return 0.0
        duck = DUCK_FACTOR if self._speaking else 1.0
        return self.master() * self._level("music_volume", 0.35) * self._ambient_gain * duck

    def ambient_allowed(self) -> bool:
        """False when a parent switched music off, in quiet mode, or at volume 0."""
        return (not self._quiet and bool(self._prefs.get("music_enabled", True))
                and self.master() > 0 and self._level("music_volume", 0.35) > 0)

    def sfx_volume(self) -> float:
        if self._quiet or not self._prefs.get("sfx_enabled", True):
            return 0.0
        return self.master() * self._level("sfx_volume", 0.4)

    # ── speech priority ──────────────────────────────────────────────
    def begin_speech(self):
        with self._lock:
            self._speaking += 1
            if self._ready:
                try:
                    self._channel(1).stop()            # effects give way to speech
                except Exception:
                    pass
            self._apply_ambient_volume()

    def end_speech(self):
        with self._lock:
            self._speaking = max(0, self._speaking - 1)
            self._apply_ambient_volume()

    def is_speaking(self) -> bool:
        return self._speaking > 0

    # ── ambient (music / soundscapes) ────────────────────────────────
    def _channel(self, index):
        import pygame
        return pygame.mixer.Channel(index)

    def play_ambient(self, sound, gain=1.0, loops=0) -> bool:
        """Play a pygame Sound on the ambient channel. Returns False if muted."""
        if not self.ensure_ready():
            return False
        with self._lock:
            self._ambient_gain = max(0.0, min(1.0, float(gain)))
            vol = self.ambient_volume()
            if vol <= 0.0:
                return False
            ch = self._channel(0)
            ch.set_volume(vol)
            ch.play(sound, loops=loops, fade_ms=600)     # no sudden onset
            self._ambient_play += 1
            return True

    def set_ambient_gain(self, gain):
        self._ambient_gain = max(0.0, min(1.0, float(gain)))
        self._apply_ambient_volume()

    def ambient_busy(self) -> bool:
        try:
            return self._ready and self._channel(0).get_busy()
        except Exception:
            return False

    def stop_ambient(self, fade_ms=250):
        if self._ready:
            try:
                self._channel(0).fadeout(fade_ms)
            except Exception:
                pass
            # SDL can lose a fade-out requested during the fade-in, and the
            # sound would then play on: make sure it ends.
            t = threading.Timer(fade_ms / 1000 + 0.05, self._end_ambient, (self._ambient_play,))
            t.daemon = True
            t.start()

    def _end_ambient(self, play_id):
        with self._lock:
            if play_id == self._ambient_play:       # not replaced by a newer sound
                try:
                    self._channel(0).stop()
                except Exception:
                    pass

    def _apply_ambient_volume(self):
        if self._ready:
            try:
                self._channel(0).set_volume(self.ambient_volume())
            except Exception:
                pass

    # ── sound effects ────────────────────────────────────────────────
    def play_sfx(self, name) -> bool:
        """Soft feedback tone. Silently skipped when muted or Wanees is talking."""
        if name not in _SFX_NOTES or self._speaking:
            return False
        vol = self.sfx_volume()
        if vol <= 0.0 or not self.ensure_ready():
            return False
        try:
            import pygame
            snd = self._sfx_cache.get(name)
            if snd is None:
                snd = self._sfx_cache[name] = pygame.sndarray.make_sound(synth_sfx(name))
            ch = self._channel(1)
            ch.set_volume(vol)
            ch.play(snd)
            return True
        except Exception as e:
            self.last_error = str(e)
            return False

    # ── global controls ──────────────────────────────────────────────
    def set_quiet(self, quiet: bool):
        self._quiet = bool(quiet)
        if self._quiet and self._ready:
            self.stop_ambient(150)
            try:
                self._channel(1).stop()
            except Exception:
                pass
        self._apply_ambient_volume()

    def is_quiet(self) -> bool:
        return self._quiet

    def stop_all(self):
        """Silence everything now — speech, music and effects."""
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
                pygame.mixer.stop()
        except Exception:
            pass

    # ── devices ──────────────────────────────────────────────────────
    def list_output_devices(self) -> list:
        try:
            import pygame
            import pygame._sdl2.audio as sdl_audio
            if not pygame.get_init():
                pygame.init()
            return list(sdl_audio.get_audio_device_names(False))
        except Exception:
            return []

    def set_output_device(self, name) -> bool:
        """Switch speakers. Falls back to the default device if `name` fails."""
        with self._lock:
            try:
                import pygame
                pygame.mixer.quit()
            except Exception:
                pass
            self._ready = False
            self._sfx_cache.clear()
            self._device = name or None
            if self.ensure_ready():
                return True
            self._device = None                     # recovery: default device
            return self.ensure_ready()

    def status(self) -> dict:
        return {
            "ready": self._ready, "device": self._device or "system default",
            "master": round(self.master(), 2), "speech": round(self.speech_volume(), 2),
            "music": round(self.ambient_volume(), 2), "sfx": round(self.sfx_volume(), 2),
            "quiet_mode": self._quiet, "speaking": self.is_speaking(),
            "last_error": self.last_error,
        }


_manager = None


def get_audio() -> AudioManager:
    global _manager
    if _manager is None:
        _manager = AudioManager()
    return _manager
