"""
Wanees — game engine (pure logic, no UI).

All eight games share one predictable shape, which is what makes them easy
for an autistic child to learn once and reuse:

    show one thing  →  ask one short question  →  tap one of a few big choices

Rules that are the same in every game
  * A wrong tap is never punished: the choice is put aside and the child
    tries again on the same question. Only a first-try answer scores.
  * A question can be answered once — a double tap never counts twice.
  * Difficulty is a level 1..3: fewer / simpler choices at level 1. The level
    moves up after a strong game and down after a hard one (per child, per
    game), so the challenge follows the child gradually.

This module has no Qt import, so every rule is unit-tested directly.
"""

import random
from dataclasses import dataclass, field

LANGS = ("en", "ar")


def tr(mapping, lang):
    return mapping.get(lang if lang in LANGS else "en") or mapping.get("en", "")


@dataclass
class Choice:
    id: str
    emoji: str
    label: str
    color: str = "#38B8B0"


@dataclass
class Round:
    question: str                 # short spoken + shown question
    target_emoji: str = ""        # big picture shown above the choices
    target_text: str = ""         # optional word under the picture
    target_face: str = ""         # a RobotFace expression to show instead
    target_color: str = ""        # a colour swatch to show instead
    choices: list = field(default_factory=list)
    answer: str = ""
    speak: str = ""               # extra line to speak (e.g. an animal sound)


class QuizGame:
    """Base class: a fixed number of rounds, each with one right choice."""

    key = ""
    title = {"en": "", "ar": ""}
    emoji = "🎮"
    color = "#4CAF90"
    how = {"en": "", "ar": ""}                # one-sentence instruction
    rounds_by_level = {1: 4, 2: 5, 3: 6}
    choices_by_level = {1: 2, 2: 3, 3: 4}

    def __init__(self, level=1, lang="en", rng=None):
        self.level = max(1, min(3, int(level)))
        self.lang = lang if lang in LANGS else "en"
        self.rng = rng or random.Random()
        self.total = self.rounds_by_level[self.level]
        self.n_choices = self.choices_by_level[self.level]
        self.round_no = 0
        self.score = 0                 # first-try correct answers
        self.tries = 0
        self.finished = False
        self.current = None
        self._wrong = set()
        self._solved = True
        self._plan = self._make_plan()

    # ── to implement per game ────────────────────────────────────────
    def _make_plan(self):
        """Return the list of round 'subjects' (length == self.total)."""
        raise NotImplementedError

    def _build(self, subject) -> Round:
        raise NotImplementedError

    # ── flow ─────────────────────────────────────────────────────────
    def next_round(self):
        """Advance. Returns the new Round, or None when the game is over."""
        if self.finished:
            return None
        if self.round_no >= self.total:
            self.finished = True
            self.current = None
            return None
        self.current = self._build(self._plan[self.round_no])
        self.round_no += 1
        self._wrong = set()
        self._solved = False
        return self.current

    def answer(self, choice_id):
        """True = correct, False = wrong (try again), None = ignored tap."""
        if self.current is None or self._solved or choice_id in self._wrong:
            return None
        self.tries += 1
        if choice_id == self.current.answer:
            if not self._wrong:
                self.score += 1
            self._solved = True
            return True
        self._wrong.add(choice_id)
        return False

    def stars(self) -> int:
        """1..3 stars — every finished game earns at least one."""
        ratio = self.score / self.total if self.total else 0
        return 3 if ratio >= 0.8 else 2 if ratio >= 0.5 else 1

    # ── helpers ──────────────────────────────────────────────────────
    def _pick(self, pool, n):
        """n distinct items, never the same one twice in a row."""
        out, last = [], None
        while len(out) < n:
            bag = list(pool)
            self.rng.shuffle(bag)
            if last is not None and len(bag) > 1 and bag[0] == last:
                bag.append(bag.pop(0))
            for item in bag:
                if len(out) < n:
                    out.append(item)
                    last = item
        return out

    def _choices(self, correct, pool):
        """The correct item plus distractors, shuffled, n_choices long."""
        others = [p for p in pool if p != correct]
        self.rng.shuffle(others)
        picked = [correct] + others[:max(0, self.n_choices - 1)]
        self.rng.shuffle(picked)
        return picked


# ══════════════════════════════════════════════════════════════════════
#  The games
# ══════════════════════════════════════════════════════════════════════
class EmotionMatch(QuizGame):
    key, emoji, color = "emotion_match", "😊", "#4CAF90"
    title = {"en": "Feelings", "ar": "المشاعر"}
    how = {"en": "Look at my face. Tap how I feel.",
           "ar": "بص على وشي. دوس على إحساسي."}
    # only expressions the robot face shows clearly and differently
    ITEMS = [
        ("happy", "😊", {"en": "Happy", "ar": "مبسوط"}, "#4CAF90"),
        ("sad", "😢", {"en": "Sad", "ar": "زعلان"}, "#6B9FD4"),
        ("surprised", "😲", {"en": "Surprised", "ar": "مندهش"}, "#F0C040"),
        ("sleepy", "😴", {"en": "Tired", "ar": "تعبان"}, "#A8B8D0"),
        ("confused", "😕", {"en": "Confused", "ar": "محتار"}, "#9B8EC4"),
        ("excited", "🤩", {"en": "Excited", "ar": "متحمس"}, "#E8956D"),
    ]

    def _make_plan(self):
        pool = self.ITEMS[:3] if self.level == 1 else self.ITEMS[:4] if self.level == 2 else self.ITEMS
        self._pool = pool
        return self._pick(pool, self.total)

    def _build(self, s):
        return Round(
            question=tr({"en": "How do I feel?", "ar": "أنا حاسس بإيه؟"}, self.lang),
            target_face=s[0], answer=s[0],
            choices=[Choice(i[0], i[1], tr(i[2], self.lang), i[3])
                     for i in self._choices(s, self._pool)])


class ColorSort(QuizGame):
    key, emoji, color = "color_sort", "🎨", "#38B8B0"
    title = {"en": "Colours", "ar": "الألوان"}
    how = {"en": "Look at the ball. Tap the box with the same colour.",
           "ar": "بص على الكورة. دوس على الصندوق اللي زي لونها."}
    ITEMS = [
        ("red", "#E05A5A", {"en": "Red", "ar": "أحمر"}),
        ("blue", "#4F8FE0", {"en": "Blue", "ar": "أزرق"}),
        ("yellow", "#F0C040", {"en": "Yellow", "ar": "أصفر"}),
        ("green", "#4CAF90", {"en": "Green", "ar": "أخضر"}),
        ("purple", "#9B6FD0", {"en": "Purple", "ar": "بنفسجي"}),
        ("orange", "#F08A4B", {"en": "Orange", "ar": "برتقالي"}),
    ]
    choices_by_level = {1: 2, 2: 3, 3: 4}

    def _make_plan(self):
        self._pool = self.ITEMS[:3] if self.level == 1 else self.ITEMS[:4] if self.level == 2 else self.ITEMS
        return self._pick(self._pool, self.total)

    def _build(self, s):
        return Round(
            question=tr({"en": "Which box is the same colour?", "ar": "أنهي صندوق نفس اللون؟"}, self.lang),
            target_color=s[1], answer=s[0],
            choices=[Choice(i[0], "📦", tr(i[2], self.lang), i[1])
                     for i in self._choices(s, self._pool)])


class RoutineOrder(QuizGame):
    key, emoji, color = "routine_order", "📅", "#6B9FD4"
    title = {"en": "My day", "ar": "يومي"}
    how = {"en": "We build the day step by step. Tap what comes next.",
           "ar": "هنرتب اليوم خطوة خطوة. دوس على اللي بييجي بعد كده."}
    STEPS = [
        ("wake", "🌅", {"en": "Wake up", "ar": "أصحى"}),
        ("teeth", "🪥", {"en": "Brush teeth", "ar": "أغسل سناني"}),
        ("breakfast", "🍳", {"en": "Breakfast", "ar": "الفطار"}),
        ("school", "🎒", {"en": "School", "ar": "المدرسة"}),
        ("play", "🎮", {"en": "Play", "ar": "ألعب"}),
        ("bath", "🛁", {"en": "Bath", "ar": "أستحمى"}),
        ("sleep", "🌙", {"en": "Sleep", "ar": "أنام"}),
    ]
    rounds_by_level = {1: 3, 2: 4, 3: 6}

    def _make_plan(self):
        # the routine is always in the same order — predictability is the point
        keep = {1: [0, 2, 3, 6], 2: [0, 1, 2, 3, 6], 3: list(range(7))}[self.level]
        self._steps = [self.STEPS[i] for i in keep]
        return list(range(1, len(self._steps)))      # ask for step 1..n-1

    def _build(self, index):
        prev, nxt = self._steps[index - 1], self._steps[index]
        later = self._steps[index:]                  # only steps not done yet
        return Round(
            question=tr({"en": "What comes next?", "ar": "إيه اللي بعد كده؟"}, self.lang),
            target_emoji=prev[1], target_text=tr(prev[2], self.lang), answer=nxt[0],
            choices=[Choice(i[0], i[1], tr(i[2], self.lang), "#6B9FD4")
                     for i in self._choices(nxt, later)])


class ShapeMatch(QuizGame):
    key, emoji, color = "shape_match", "🔷", "#F0B040"
    title = {"en": "Shapes", "ar": "الأشكال"}
    how = {"en": "Look at the shape. Tap the same shape.",
           "ar": "بص على الشكل. دوس على نفس الشكل."}
    ITEMS = [
        ("circle", "⚫", {"en": "Circle", "ar": "دايرة"}),
        ("square", "⬛", {"en": "Square", "ar": "مربع"}),
        ("triangle", "🔺", {"en": "Triangle", "ar": "مثلث"}),
        ("star", "⭐", {"en": "Star", "ar": "نجمة"}),
        ("heart", "❤️", {"en": "Heart", "ar": "قلب"}),
        ("diamond", "🔷", {"en": "Diamond", "ar": "معيّن"}),
    ]

    def _make_plan(self):
        self._pool = self.ITEMS[:3] if self.level == 1 else self.ITEMS[:4] if self.level == 2 else self.ITEMS
        return self._pick(self._pool, self.total)

    def _build(self, s):
        return Round(
            question=tr({"en": "Find the same shape.", "ar": "دوّر على نفس الشكل."}, self.lang),
            target_emoji=s[1], target_text=tr(s[2], self.lang), answer=s[0],
            choices=[Choice(i[0], i[1], tr(i[2], self.lang), "#F0B040")
                     for i in self._choices(s, self._pool)])


class AnimalSounds(QuizGame):
    key, emoji, color = "animals", "🐶", "#FFB347"
    title = {"en": "Animal sounds", "ar": "أصوات الحيوانات"}
    how = {"en": "Listen to the sound. Tap the animal.",
           "ar": "اسمع الصوت. دوس على الحيوان."}
    ITEMS = [
        ("dog", "🐶", {"en": "Dog", "ar": "كلب"}, {"en": "Woof woof!", "ar": "هَو هَو!"}),
        ("cat", "🐱", {"en": "Cat", "ar": "قطة"}, {"en": "Meow meow!", "ar": "نَو نَو!"}),
        ("cow", "🐄", {"en": "Cow", "ar": "بقرة"}, {"en": "Moo!", "ar": "موووو!"}),
        ("sheep", "🐑", {"en": "Sheep", "ar": "خروف"}, {"en": "Baa baa!", "ar": "ماء ماء!"}),
        ("duck", "🦆", {"en": "Duck", "ar": "بطة"}, {"en": "Quack quack!", "ar": "واك واك!"}),
        ("lion", "🦁", {"en": "Lion", "ar": "أسد"}, {"en": "Roar!", "ar": "رررر!"}),
    ]

    def _make_plan(self):
        self._pool = self.ITEMS[:3] if self.level == 1 else self.ITEMS[:4] if self.level == 2 else self.ITEMS
        return self._pick(self._pool, self.total)

    def _build(self, s):
        sound = tr(s[3], self.lang)
        return Round(
            question=tr({"en": "Who says this?", "ar": "مين بيقول كده؟"}, self.lang),
            target_emoji="🔊", target_text=sound, speak=sound, answer=s[0],
            choices=[Choice(i[0], i[1], tr(i[2], self.lang), "#FFB347")
                     for i in self._choices(s, self._pool)])


class Counting(QuizGame):
    key, emoji, color = "counting", "🔢", "#38B8B0"
    title = {"en": "Counting", "ar": "العدّ"}
    how = {"en": "Count the pictures. Tap the number.",
           "ar": "عدّ الصور. دوس على الرقم."}
    OBJECTS = ["🍎", "⭐", "🐟", "🚗", "🎈", "🌸"]
    MAX = {1: 3, 2: 5, 3: 8}

    def _make_plan(self):
        return self._pick(range(1, self.MAX[self.level] + 1), self.total)

    def _build(self, n):
        numbers = self._choices(n, range(1, self.MAX[self.level] + 1))
        return Round(
            question=tr({"en": "How many?", "ar": "كام واحدة؟"}, self.lang),
            target_emoji=self.rng.choice(self.OBJECTS) * n, answer=str(n),
            choices=[Choice(str(k), "", str(k), "#38B8B0") for k in sorted(numbers)])


class Opposites(QuizGame):
    key, emoji, color = "opposite", "↔️", "#A695FF"
    title = {"en": "Opposites", "ar": "العكس"}
    how = {"en": "Look at the picture. Tap the opposite.",
           "ar": "بص على الصورة. دوس على عكسها."}
    PAIRS = [
        (("hot", "🌞", {"en": "Hot", "ar": "سخن"}), ("cold", "🥶", {"en": "Cold", "ar": "ساقع"})),
        (("up", "⬆️", {"en": "Up", "ar": "فوق"}), ("down", "⬇️", {"en": "Down", "ar": "تحت"})),
        (("big", "🐘", {"en": "Big", "ar": "كبير"}), ("small", "🐜", {"en": "Small", "ar": "صغير"})),
        (("day", "☀️", {"en": "Day", "ar": "نهار"}), ("night", "🌙", {"en": "Night", "ar": "ليل"})),
        (("fast", "🐇", {"en": "Fast", "ar": "سريع"}), ("slow", "🐢", {"en": "Slow", "ar": "بطيء"})),
        (("happy", "😊", {"en": "Happy", "ar": "مبسوط"}), ("sad", "😢", {"en": "Sad", "ar": "زعلان"})),
    ]

    def _make_plan(self):
        pairs = self.PAIRS[:3] if self.level == 1 else self.PAIRS[:4] if self.level == 2 else self.PAIRS
        self._pairs = pairs
        plan = self._pick(pairs, self.total)
        return [(p, self.rng.random() < 0.5) for p in plan]

    def _build(self, subject):
        pair, flip = subject
        shown, correct = (pair[1], pair[0]) if flip else (pair[0], pair[1])
        # distractors: never the shown item itself, never its partner twice
        pool = [item for p in self._pairs for item in p if item != shown]
        return Round(
            question=tr({"en": "What is the opposite?", "ar": "إيه العكس؟"}, self.lang),
            target_emoji=shown[1], target_text=tr(shown[2], self.lang), answer=correct[0],
            choices=[Choice(i[0], i[1], tr(i[2], self.lang), "#A695FF")
                     for i in self._choices(correct, pool)])


class MemoryGame:
    """Find the pairs. Level sets the number of pairs: 3 / 4 / 6."""

    key, emoji, color = "memory", "🧠", "#D8A0E8"
    title = {"en": "Memory", "ar": "الذاكرة"}
    how = {"en": "Tap two cards. Find the two that are the same.",
           "ar": "دوس على كارتين. دوّر على الاتنين اللي زي بعض."}
    EMOJIS = ["🐶", "🐱", "🐰", "🦊", "🐻", "🐼"]
    PAIRS = {1: 3, 2: 4, 3: 6}

    def __init__(self, level=1, lang="en", rng=None):
        self.level = max(1, min(3, int(level)))
        self.lang = lang if lang in LANGS else "en"
        self.rng = rng or random.Random()
        self.pairs = self.PAIRS[self.level]
        self.cards = self.EMOJIS[:self.pairs] * 2
        self.rng.shuffle(self.cards)
        self.matched = [False] * len(self.cards)
        self.face_up = []              # indices currently shown, not matched
        self.total = self.pairs
        self.score = 0                 # pairs found
        self.tries = 0
        self.finished = False

    def flip(self, idx):
        """Returns one of: "ignored", "first", "match", "miss".

        After "miss" the two cards stay visible until the view calls
        hide_miss(); until then every flip is ignored (no fast-tap bugs).
        """
        if (self.finished or not 0 <= idx < len(self.cards) or self.matched[idx]
                or idx in self.face_up or len(self.face_up) >= 2):
            return "ignored"
        self.face_up.append(idx)
        if len(self.face_up) == 1:
            return "first"
        self.tries += 1
        a, b = self.face_up
        if self.cards[a] == self.cards[b]:
            self.matched[a] = self.matched[b] = True
            self.face_up = []
            self.score += 1
            self.finished = self.score == self.pairs
            return "match"
        return "miss"

    def hide_miss(self):
        self.face_up = []

    def stars(self) -> int:
        extra = self.tries - self.pairs          # tries beyond a perfect game
        return 3 if extra <= self.pairs else 2 if extra <= self.pairs * 2 else 1


GAMES = [EmotionMatch, ColorSort, RoutineOrder, MemoryGame,
         ShapeMatch, AnimalSounds, Counting, Opposites]
GAME_BY_KEY = {g.key: g for g in GAMES}


def next_level(level: int, score: int, total: int) -> int:
    """Gradual difficulty: up after ≥80 % first-try, down below 40 %."""
    ratio = score / total if total else 0
    if ratio >= 0.8:
        return min(3, level + 1)
    if ratio < 0.4:
        return max(1, level - 1)
    return level
