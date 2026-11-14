"""
Wanees — per-child AAC board (built-in cards + parent customisation).

A parent can hide built-in cards a child does not use and add their own
(a favourite toy, a sibling's name, a food). Protected cards — no, stop,
break, help, discomfort — are never hidden, whatever is stored.
"""

import database.db_manager as db
from aac import vocabulary as vocab

MAX_PER_PAGE = 6


def is_protected(card_key: str) -> bool:
    card = vocab.CARDS.get(card_key)
    return bool(card and card.protected)


def set_hidden(child_id, card_key: str, hidden: bool) -> bool:
    """Hide/show a built-in card. Protected cards cannot be hidden."""
    if hidden and is_protected(card_key):
        return False
    db.set_aac_card_hidden(child_id, card_key, hidden)
    return True


def board(child_id, category: str, lang: str):
    """Cards to show for a category, as plain dicts ready for the UI.

    Built-in cards first (fixed order — a card never moves), then the
    parent's custom cards for that category.
    """
    hidden = db.get_hidden_aac_cards(child_id) if child_id else set()
    out = []
    for c in vocab.cards_in(category):
        if c.key in hidden and not c.protected:
            continue
        out.append({"key": c.key, "emoji": c.emoji, "label": vocab.text(c.label, lang),
                    "color": c.color, "custom": None})
    if child_id:
        for row in db.list_custom_aac_cards(child_id):
            if row["category"] == category:
                out.append({"key": f"custom:{row['card_id']}", "emoji": row["emoji"],
                            "label": row["label"], "color": "#5A6F8A", "custom": row})
    return out


def pages(cards, size: int = MAX_PER_PAGE):
    """Split a board into pages of at most `size` cards (limited choices)."""
    return [cards[i:i + size] for i in range(0, len(cards), size)] or [[]]


def core_cards(lang: str):
    return [{"key": k, "emoji": vocab.CARDS[k].emoji,
             "label": vocab.text(vocab.CARDS[k].label, lang),
             "color": vocab.CARDS[k].color, "custom": None}
            for k in vocab.CORE_KEYS]


def card_dict(key: str, lang: str):
    c = vocab.CARDS[key]
    return {"key": c.key, "emoji": c.emoji, "label": vocab.text(c.label, lang),
            "color": c.color, "custom": None}
