"""Clinical scoring and program rules. No database access, so a clinician can review them line by line."""

from dataclasses import dataclass

WEEKS = 6
LESSONS = [
    ("Your sleep window", "Spend less time awake in bed. Keep the same wake time every day, and go to bed no "
     "earlier than your window allows."),
    ("Bed is for sleep", "If you are awake for about 20 minutes, get up, do something quiet in low light, and "
     "go back when you feel sleepy."),
    ("Putting worry on a schedule", "Set 15 minutes in the early evening to write worries down with one next "
     "step each. At night, tell yourself it is already on the list."),
    ("Checking sleep thoughts", "Write the thought that keeps you up, then the evidence for and against it. "
     "One poor night is rarely the disaster it feels like at 3 am."),
    ("Wind-down that you will keep", "Pick a 30 minute routine you can repeat on your worst day, not your best."),
    ("Staying well", "List your early warning signs and the first two things you will do when you see them."),
]

# Insomnia Severity Index: seven items, each 0 to 4.
ISI_ITEMS = 7
# Thresholds from Morin et al., Sleep 2011;34(5):601-608.
RESPONSE_DROP = 8
REMISSION_BELOW = 8
# PHQ-2 screen (two items, each 0 to 3); 3 or more calls for follow-up.
MOOD_FOLLOW_UP = 3

MIN_WINDOW = 330
MAX_WINDOW = 540
WINDOW_STEP = 15
NIGHTS_NEEDED = 5


class Rejected(ValueError):
    """Input that cannot be true or is out of range."""


def isi_score(answers: list[int]) -> int:
    if len(answers) != ISI_ITEMS or any(a not in range(5) for a in answers):
        raise Rejected("Answer all seven sleep questions on the 0 to 4 scale.")
    return sum(answers)


def severity(score: int) -> str:
    if score < 8:
        return "No clinical insomnia"
    if score < 15:
        return "Subthreshold"
    if score < 22:
        return "Moderate"
    return "Severe"


def mood_score(answers: list[int]) -> int:
    if len(answers) != 2 or any(a not in range(4) for a in answers):
        raise Rejected("Answer both mood questions.")
    return sum(answers)


def outcome(baseline: int | None, latest: int | None, check_ins: int) -> str:
    if baseline is None or latest is None or check_ins < 2:
        return "Too early"
    if latest < REMISSION_BELOW and baseline >= REMISSION_BELOW:
        return "Remission"
    if baseline - latest >= RESPONSE_DROP:
        return "Responded"
    return "Not yet"


def check_night(minutes_in_bed: int, minutes_asleep: int) -> None:
    if not 60 <= minutes_in_bed <= 960:
        raise Rejected("Time in bed must be between 1 and 16 hours.")
    if not 0 <= minutes_asleep <= minutes_in_bed:
        raise Rejected("Time asleep cannot be longer than time in bed.")


@dataclass(frozen=True)
class Advice:
    nights: int
    efficiency: int | None
    window_minutes: int
    change: int
    reason: str


def window_advice(nights: list[tuple[int, int]], window: int) -> Advice:
    """Weekly sleep-window step from (in bed, asleep) pairs for the last seven nights."""
    in_bed = sum(n[0] for n in nights)
    efficiency = round(100 * sum(n[1] for n in nights) / in_bed) if in_bed else None
    if efficiency is None or len(nights) < NIGHTS_NEEDED:
        missing = NIGHTS_NEEDED - len(nights)
        return Advice(len(nights), efficiency, window, 0, f"Log {missing} more night(s) before the window changes.")
    if efficiency >= 90:
        new, why = window + WINDOW_STEP, "You slept through 90% or more of your time in bed, so it widens."
    elif efficiency >= 85:
        new, why = window, "Sleep efficiency is between 85% and 89%, so the window stays."
    else:
        new, why = window - WINDOW_STEP, "Sleep efficiency is under 85%, so the window tightens."
    new = min(MAX_WINDOW, max(MIN_WINDOW, new))
    if new == window and efficiency not in range(85, 90):
        why = "The window is already at its safety limit."
    return Advice(len(nights), efficiency, new, new - window, why)


def bedtime(wake_time: str, window: int) -> str:
    hours, minutes = map(int, wake_time.split(":"))
    total = (hours * 60 + minutes - window) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"
