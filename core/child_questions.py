"""The questions a parent answers about their child.

One list drives the profile-creation screen, the parent's "About my child"
screen, the AI prompt and the speech recogniser's name hints, so a question
added here shows up everywhere and is actually used in conversations.

Every question is separate (favourite game, favourite song, ...) so the
parent answers one small thing at a time and Wanees can use each answer on
its own ("Do you want to sing Baby Shark?").
"""

# Sections of (key, question, example, long_answer).
# long_answer=True -> a multi-line box; False -> a one-line box.
SECTIONS = [
    ("Name and family", [
        ("nickname", "What does your child like to be called?", "e.g. Seif, Sefo", False),
        ("mother", "Mother's name (what the child calls her)", "e.g. Mama Heba", False),
        ("father", "Father's name (what the child calls him)", "e.g. Baba Ahmed", False),
        ("siblings", "Brothers and sisters — names and ages", "e.g. little sister Lina (4), brother Omar (10)", False),
        ("grandparents", "Grandparents and other family they love", "e.g. Teta Samia, uncle Karim", False),
        ("family", "Anyone else at home?", "e.g. our nanny Om Ali", False),
        ("friends", "Best friends' names", "e.g. Youssef from class", False),
        ("pets", "Pets and their names", "e.g. a cat called Lulu", False),
    ]),
    ("School and therapy", [
        ("school", "School name and class", "e.g. Grade 2 at Al-Nour School", False),
        ("teacher", "Teacher's name", "e.g. Miss Sara", False),
        ("school_days", "School days and hours", "e.g. Sunday to Thursday, 8:00 to 1:00", False),
        ("therapy", "Therapies and therapists (what, who, which days)",
         "e.g. speech therapy with Dr. Mona on Sundays and Wednesdays", True),
    ]),
    ("Favourite things", [
        ("fav_game", "Favourite game", "e.g. hide and seek, Minecraft", False),
        ("fav_song", "Favourite song", "e.g. Baby Shark, the alphabet song", False),
        ("fav_show", "Favourite cartoon or show", "e.g. Bluey, Paw Patrol", False),
        ("fav_character", "Favourite character or hero", "e.g. Spider-Man, Elsa", False),
        ("fav_food", "Favourite food", "e.g. koshari, chicken and rice", False),
        ("fav_snack", "Favourite snack or drink", "e.g. chocolate, mango juice", False),
        ("fav_toy", "Favourite toy", "e.g. LEGO, a blue car", False),
        ("fav_color", "Favourite colour", "e.g. blue", False),
        ("fav_animal", "Favourite animal", "e.g. lions, cats", False),
        ("fav_place", "Favourite place to go", "e.g. the club, the park, Teta's house", False),
        ("fav_book", "Favourite book or story", "e.g. The Very Hungry Caterpillar", False),
        ("fav_activity", "Favourite activity", "e.g. drawing, swimming, building", False),
        ("interests", "Special interests — things they could talk about for hours",
         "e.g. trains, planets, flags of the world", True),
        ("favorites", "Anything else they love", "e.g. bubbles, the lift button", True),
    ]),
    ("Dislikes and senses", [
        ("dislikes", "Things they dislike or refuse", "e.g. wet clothes, waiting in lines", True),
        ("disliked_food", "Foods they will not eat", "e.g. anything green, mixed textures", False),
        ("fears", "Things that scare them", "e.g. dogs, the dark, thunder", False),
        ("sensory", "Sensory sensitivities (sounds, light, touch, smells, textures)",
         "e.g. covers ears at loud noise, does not like bright light", True),
    ]),
    ("Feelings and calming", [
        ("meltdown_signs", "What usually upsets them, and the early warning signs",
         "e.g. unexpected changes; starts rocking and humming before a meltdown", True),
        ("calming", "What calms them down — the exact words or steps that work",
         "e.g. 'Slow breaths with me', counting to 10, squeezing a pillow", True),
        ("comfort_object", "A comfort object they like to hold", "e.g. a soft rabbit called Bunny", False),
        ("praise", "How do they like to be praised?",
         "e.g. a calm 'good job', high five, earning a star — not loud cheering", False),
    ]),
    ("Talking and daily life", [
        ("communication", "How do they communicate?",
         "e.g. short sentences, some signs, picture cards", True),
        ("special_words", "Special words they use (and what they mean)",
         "e.g. 'tummy' = hungry, 'all done' = stop", True),
        ("wake_time", "Wake-up time", "e.g. 7:00", False),
        ("meal_times", "Meal times", "e.g. breakfast 7:30, lunch 2:00, dinner 7:00", False),
        ("bedtime", "Bedtime", "e.g. 8:30", False),
        ("routine", "Anything else about the daily routine", "e.g. tablet time after homework", True),
    ]),
    ("Goals and care", [
        ("goals", "Goals you are working on together",
         "e.g. saying hello, waiting for a turn, naming feelings", True),
        ("avoid", "Topics or words Wanees must never use",
         "e.g. do not mention the hospital; do not say 'bad boy'", True),
        ("allergies", "Allergies", "e.g. peanuts", False),
        ("health", "Medicine or other health notes (optional)", "e.g. medicine at 8 pm", True),
    ]),
]

# Flat list of (key, question, example) — kept for older callers.
QUESTIONS = [(k, q, ex) for _, items in SECTIONS for k, q, ex, _long in items]
QUESTION_KEYS = [q[0] for q in QUESTIONS]

# Short labels for the AI prompt (English is fine: the model translates).
_PROMPT_LABELS = {
    "nickname": "Likes to be called",
    "mother": "Mother", "father": "Father", "siblings": "Brothers and sisters",
    "grandparents": "Grandparents / other family", "family": "Also at home",
    "friends": "Best friends", "pets": "Pets",
    "school": "School", "teacher": "Teacher", "school_days": "School days",
    "therapy": "Therapies",
    "fav_game": "Favourite game", "fav_song": "Favourite song",
    "fav_show": "Favourite cartoon/show", "fav_character": "Favourite character",
    "fav_food": "Favourite food", "fav_snack": "Favourite snack/drink",
    "fav_toy": "Favourite toy", "fav_color": "Favourite colour",
    "fav_animal": "Favourite animal", "fav_place": "Favourite place",
    "fav_book": "Favourite book/story", "fav_activity": "Favourite activity",
    "interests": "Special interests", "favorites": "Also loves",
    "dislikes": "Dislikes", "disliked_food": "Will not eat", "fears": "Scared of",
    "sensory": "Sensory sensitivities",
    "meltdown_signs": "What upsets them / early warning signs",
    "calming": "What calms them (use these exact strategies)",
    "comfort_object": "Comfort object", "praise": "How to praise them",
    "communication": "How they communicate",
    "special_words": "Their special words (understand these)",
    "wake_time": "Wakes up", "meal_times": "Meal times", "bedtime": "Bedtime",
    "routine": "Daily routine",
    "goals": "Goals the family is working on",
    "avoid": "NEVER mention or say",
    "allergies": "Allergies", "health": "Health notes",
}

# Answers whose words are names the microphone should listen for.
NAME_KEYS = ["nickname", "mother", "father", "siblings", "grandparents", "family",
             "friends", "pets", "school", "teacher", "fav_game", "fav_song",
             "fav_show", "fav_character", "fav_toy", "fav_place", "comfort_object"]


def describe_for_prompt(details: dict) -> str:
    """Bullet list of the parent's answers for the system prompt."""
    details = details or {}
    lines = [f"  • {_PROMPT_LABELS.get(k, k)}: {details[k]}"
             for k in QUESTION_KEYS if (details.get(k) or "").strip()]
    return "\n".join(lines) or "  • (the parent has not filled this in yet)"
