"""Game difficulty levels. The multiplier scales rock and drone speed and spawn rates."""

EASY = "easy"
MEDIUM = "medium"
HARD = "hard"
DEFAULT_DIFFICULTY = MEDIUM
# difficulty -> multiplier of rock/drone speed and spawn rate (spawn intervals are divided by it)
DIFFICULTY_MULTIPLIERS = {EASY: 0.75, MEDIUM: 1.0, HARD: 1.3}


def normalize_difficulty(value):
    """Return the difficulty name for a user value ("Easy", " HARD "...), or None if it is not valid."""
    name = str(value).strip().lower()
    if name in DIFFICULTY_MULTIPLIERS:
        return name
    return None


def difficulty_multiplier(difficulty):
    """Speed / spawn-rate multiplier of a difficulty (1.0 for unknown values)."""
    return DIFFICULTY_MULTIPLIERS.get(difficulty, DIFFICULTY_MULTIPLIERS[DEFAULT_DIFFICULTY])
