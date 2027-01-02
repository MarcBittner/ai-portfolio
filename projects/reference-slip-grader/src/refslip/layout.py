"""What is known about a plate before any cup is read. The grader may use these; nothing more."""

CUPS = 96
LIMIT = 50.0
NOISE = 0.012
REFERENCE_STRENGTH = 50.0
REFERENCE_POSITIONS = (1, 14, 28, 42, 56, 69, 83, 96)
KNOWN = {2: 10.0, 3: 20.0, 4: 30.0, 5: 40.0, 6: 60.0, 7: 70.0, 8: 80.0, 9: 90.0}
UNKNOWN_POSITIONS = tuple(
    p for p in range(1, CUPS + 1) if p not in REFERENCE_POSITIONS and p not in KNOWN
)
# The moment of a reading taken now, after the last cup.
NOW = CUPS + 1
FRESH = "fresh reference"


def signal(strength: float) -> float:
    return 0.05 + 0.02 * strength
