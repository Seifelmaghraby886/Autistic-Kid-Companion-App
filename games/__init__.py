"""Wanees games — pure-logic engine (games.engine) and the per-child level store."""

import database.db_manager as db
from games.engine import GAME_BY_KEY, GAMES, next_level


def get_level(child_id, game_key) -> int:
    try:
        return max(1, min(3, int(db.get_setting(f"game_level:{child_id}:{game_key}", 1))))
    except Exception:
        return 1


def record_result(child_id, game_key, level, score, total) -> int:
    """Store the outcome, move the level gradually, return the new level."""
    new = next_level(level, score, total)
    try:
        db.set_setting(f"game_level:{child_id}:{game_key}", new)
        db.log_interaction(child_id, "game",
                           f"{game_key} level {level}: {score}/{total}")
    except Exception:
        pass
    return new


__all__ = ["GAMES", "GAME_BY_KEY", "get_level", "record_result", "next_level"]
