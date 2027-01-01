"""Is it one reading or two, and which may be shown? Four answers, each with the rule that gave it."""

from dataclasses import dataclass
from datetime import date, datetime
from itertools import product

from .pairs import DISAGREE, LOCAL, NEWER, SAME, TWO, Pair
from .records import SOURCES, Record

# Chosen by calibrate() on the first 200 made-up pairs. A test repeats the choice.
GAP_MINUTES = 1
ROUNDING_MMHG = 3
# Our own choice for calibrate(): one disagreement that slips through counts as five needless questions.
SLIP_WEIGHT = 5
KPA_IN_MMHG = 7.50062
SHOW_FIRST = ["practice", "outside", "home"]


@dataclass(frozen=True)
class Decision:
    answer: str
    rule: str
    keeps: Record | None = None  # the record whose value stands, when no person is needed


def values(r: Record) -> tuple[float, float]:
    """Upper and lower number in millimeters of mercury."""
    factor = KPA_IN_MMHG if r.unit == "kPa" else 1
    return round(r.systolic * factor, 1), round(r.diastolic * factor, 1)


def day(r: Record) -> date:
    """The day on the practice's own clock."""
    if len(r.taken) == 10:
        return date.fromisoformat(r.taken)
    return moment(r).astimezone(LOCAL).date()


def moment(r: Record) -> datetime:
    if len(r.taken) == 10:
        return datetime.combine(date.fromisoformat(r.taken), datetime.min.time(), LOCAL)
    return datetime.fromisoformat(r.taken)


def withdrawn(r: Record) -> bool:
    return r.status == "entered-in-error"


def current(records: list[Record]) -> list[Record]:
    """The newest version of every record, without the withdrawn ones."""
    newest: dict[tuple[str, str], Record] = {}
    for r in records:
        key = (r.source, r.number)
        if key not in newest or r.version > newest[key].version:
            newest[key] = r
    return [r for r in newest.values() if not withdrawn(r)]


def _agree(a: Record, b: Record, rounding: float) -> bool:
    # kPa is written with one decimal, so converting it back can be off by a few tenths.
    return all(abs(x - y) <= rounding + 0.4 for x, y in zip(values(a), values(b), strict=True))


def _first(a: Record, b: Record) -> Record:
    return min((a, b), key=lambda r: SHOW_FIRST.index(r.source))


def decide(a: Record, b: Record, gap: int = GAP_MINUTES, rounding: float = ROUNDING_MMHG) -> Decision:
    if (a.source, a.number) == (b.source, b.number) and a.version != b.version:
        newer = max(a, b, key=lambda r: r.version)
        rule = f"{SOURCES[a.source]} has a later version of this record; the older one is kept, not used"
        return Decision(NEWER, rule, None if withdrawn(newer) else newer)

    day_only = len(a.taken) == 10 or len(b.taken) == 10
    if day_only:
        if day(a) != day(b):
            return Decision(TWO, "taken on different days")
        if _agree(a, b, rounding):
            return Decision(SAME, "one record has only the day, and the numbers agree", _first(a, b))
        return Decision(DISAGREE, "one record has only the day and the numbers disagree, so a person must look")

    if abs((moment(a) - moment(b)).total_seconds()) > gap * 60:
        return Decision(TWO, f"taken more than {gap} minutes apart on one clock")
    if a.source == b.source and a.number != b.number and moment(a) != moment(b):
        return Decision(TWO, "one system gave each its own number and its own time")
    if _agree(a, b, rounding):
        rule = f"at most {gap} minutes apart and the numbers agree within {rounding:g} mm Hg"
        return Decision(SAME, rule, _first(a, b))
    if _agree(a, Record(b.source, b.number, b.taken, b.diastolic, b.systolic, b.unit), rounding):
        return Decision(DISAGREE, "one time, and the upper and lower number look exchanged")
    return Decision(DISAGREE, "one time, and the numbers disagree")


@dataclass(frozen=True)
class Score:
    disagreements: int
    slipped: int  # real disagreements that were not held
    harmless: int
    asked_needlessly: int  # harmless pairs sent to a person
    wrong_otherwise: int  # harmless pairs given another of the four answers


def evaluate(made: list[Pair], gap: int = GAP_MINUTES, rounding: float = ROUNDING_MMHG) -> Score:
    answers = [(p.truth, decide(p.first, p.second, gap, rounding).answer) for p in made]
    disagreements = sum(truth == DISAGREE for truth, _ in answers)
    return Score(
        disagreements=disagreements,
        slipped=sum(truth == DISAGREE != got for truth, got in answers),
        harmless=len(answers) - disagreements,
        asked_needlessly=sum(truth != DISAGREE == got for truth, got in answers),
        wrong_otherwise=sum(DISAGREE not in (truth, got) and truth != got for truth, got in answers),
    )


def calibrate(made: list[Pair]) -> tuple[int, int]:
    """The allowed gap and rounding with the lowest cost; ties go to the strictest."""

    def cost(choice: tuple[int, int]) -> tuple[int, int, int]:
        s = evaluate(made, *choice)
        return (SLIP_WEIGHT * s.slipped + s.asked_needlessly + s.wrong_otherwise, *choice)

    return min(product((0, 1, 2, 3, 5, 10, 15, 30), (0, 1, 2, 3, 5)), key=cost)
