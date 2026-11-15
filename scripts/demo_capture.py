"""
Run the REAL Wanees window (not headless) through the main child journey,
save a screenshot of every step into docs/screenshots/, and print measured
performance numbers.

    py -3.11 scripts/demo_capture.py

It works on a temporary COPY of the database, so nothing it taps ends up in
a child's real history. Speech is real (you will hear Wanees); microphone
and camera are switched off in the copy; the robot body is simulated.
"""
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

T_PROCESS = time.time()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
_copy = Path(tempfile.mkdtemp(prefix="wanees_demo_")) / "demo.db"
shutil.copyfile(ROOT / "database" / "wanees.db", _copy)
os.environ["WANEES_DB"] = str(_copy)
os.environ["WANEES_WINDOWED"] = "1"

import psutil  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import database.db_manager as db  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
proc = psutil.Process()
metrics = {}


def main():
    lang = sys.argv[1] if len(sys.argv) > 1 else "ar"
    child = next((c for c in db.get_all_children() if c["language"] == lang), None)
    if child is None:
        print("no child with language", lang)
        return
    cid = child["child_id"]
    db.set_setting("active_child_id", cid)
    db.set_setting("first_run", False)
    db.update_robot_prefs(cid, microphone_enabled=False, camera_enabled=False)

    from audio.audio_manager import get_audio
    get_audio().ensure_ready()
    app = QApplication(sys.argv)
    import main as wanees
    win = wanees.WaneesMainWindow()
    win.resize(1280, 800)
    import pygame

    def shot(name):
        app.processEvents()
        win.grab().save(str(OUT / f"{name}.png"))
        print("  screenshot:", name)

    def screen():
        return win._current_screen

    def steps():
        # ── boot ─────────────────────────────────────────────────────
        while type(screen()).__name__ != "WaneesShell":
            yield 100
        metrics["startup_s"] = round(time.time() - T_PROCESS, 2)
        metrics["rss_home_mb"] = round(proc.memory_info().rss / 1e6)
        t0 = time.time()
        while not pygame.mixer.music.get_busy() and time.time() - t0 < 15:
            yield 50
        metrics["greeting_audio_after_home_s"] = round(time.time() - t0, 2)
        yield 1500
        shot("01_home_face_speaking")
        while pygame.mixer.music.get_busy():
            yield 200
        yield 600
        shot("02_home_idle")
        proc.cpu_percent(None)
        yield 5000
        metrics["cpu_idle_home_pct_of_one_core"] = proc.cpu_percent(None)

        # ── AAC: I feel -> sad -> choices ────────────────────────────
        shell = screen()
        shell._on_card("_cat:feelings")
        yield 500
        shot("03_aac_feelings")
        t0 = time.time()
        shell._on_card("sad")
        while not pygame.mixer.music.get_busy() and time.time() - t0 < 10:
            yield 10
        metrics["aac_tap_to_voice_ms_cached"] = round((time.time() - t0) * 1000)
        yield 1200
        shot("04_aac_sad_comfort_choices")
        while pygame.mixer.music.get_busy():
            yield 200
        # ── offer + break / quiet ────────────────────────────────────
        shell.interaction.offer("calm")
        yield 2500
        shot("05_offer_yes_no")
        shell._on_card("no")
        yield 2500
        shell._on_card("break")
        yield 3500
        shot("06_quiet_mode")
        shell._on_card("_ready")
        yield 500
        # ── play -> games ────────────────────────────────────────────
        shell._on_card("_cat:play")
        yield 500
        shot("07_aac_play")
        shell._on_card("games")
        while type(screen()).__name__ != "GamesScreen":
            yield 200
        yield 1500
        shot("08_games_lobby")
        from games.engine import EmotionMatch, Counting
        g = screen()
        g._show_intro(EmotionMatch)
        yield 3500
        shot("09_game_intro")
        g._start_game()
        yield 1200
        shot("10_game_play_feelings")
        view, game = g._view, g._game
        while game.current is not None and g.current_stage() == "play":
            btn = next(b for c, b in zip(game.current.choices, view._buttons)
                       if c.id == game.current.answer)
            btn.click()
            yield 400
            if game.round_no == 1:
                shot("11_game_correct_feedback")
            yield 1300
        yield 2500
        shot("12_game_finished")
        g._show_lobby(announce=False)
        g._show_intro(Counting)
        yield 500
        g._start_game()
        yield 1500
        shot("13_game_counting")
        # quick AAC overlay inside an activity
        win._quick_aac.expand()
        yield 400
        shot("14_quick_aac_in_game")
        win._quick_aac.collapse()
        # ── other activities ─────────────────────────────────────────
        for dest, name in (("calm", "15_calm_zone"), ("schedule", "16_visual_schedule"),
                           ("comms", "17_picture_board"), ("music", "18_music")):
            win._navigate(dest)
            yield 1500
            shot(name)
        metrics["rss_after_tour_mb"] = round(proc.memory_info().rss / 1e6)
        # ── parent side (PIN dialog skipped: opened directly) ────────
        from ui.parent_hub import ParentHubScreen
        hub = ParentHubScreen(cid, win._parent_id)
        hub.navigate.connect(win._navigate)
        hub.go_back.connect(win._show_shell)
        win._switch_to(hub)
        yield 1200
        shot("19_parent_hub")
        win._show_robot_settings()
        yield 800
        for i, name in enumerate(("20_settings_sound", "21_settings_privacy", "22_settings_sensory",
                                  "23_settings_aac", "24_settings_schedule", "25_settings_body")):
            screen()._tabs.setCurrentIndex(i)
            yield 400
            shot(name)
        win._show_shell()
        yield 1500
        shot("26_back_home")
        t0 = time.time()
        win.close()
        metrics["shutdown_s"] = round(time.time() - t0, 2)
        print("METRICS", metrics)
        yield 200
        os._exit(0)

    it = steps()

    def pump():
        try:
            delay = next(it)
        except StopIteration:
            return
        QTimer.singleShot(delay, pump)

    QTimer.singleShot(0, pump)
    app.exec()


if __name__ == "__main__":
    main()
