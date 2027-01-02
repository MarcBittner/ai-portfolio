"""The shape of a collection's path, shared by generator, queue engine and method. It holds no brand's values."""

from dataclasses import dataclass, field

STEPS = ("mood", "concept", "review", "tech", "sample", "fit", "pictures", "linesheet")
STEP_NAMES = {
    "mood": "Mood and idea",
    "concept": "Concept drawings",
    "review": "Design review",
    "tech": "Tech pack",
    "sample": "First sample",
    "fit": "Fit and line review",
    "pictures": "Selling pictures",
    "linesheet": "Line sheet",
}
ROLE_NAMES = {
    "designer": "Designer",
    "head_design": "Head of design",
    "tech_designer": "Technical designer",
    "head_merch": "Head of merchandising",
    "head_sales": "Head of sales",
    "content": "Picture producer",
    "sales_coord": "Sales coordinator",
}
AI_STEPS = ("concept", "tech", "pictures", "linesheet")
STYLES = 48


@dataclass(frozen=True)
class Assumption:
    """What AI is assumed to do at one step. Not measured: a trial has to measure it."""

    share: float
    checker: str
    check_hours: float
    checks: str
    # Extra work this draft causes for a second person.
    review_factor: float = 1.0
    approve_extra: float = 0.0


ASSUMPTIONS = {
    "concept": Assumption(0.6, "designer", 0.75, "fit to the season's idea and the designer's own reworking",
                          review_factor=1.8),
    "tech": Assumption(0.5, "tech_designer", 1.5, "every measurement against the last approved fit of a similar style"),
    "pictures": Assumption(0.7, "content", 1.0, "the garment against the sample: colour, cut, print, trims",
                           approve_extra=0.25),
    "linesheet": Assumption(0.6, "sales_coord", 0.5, "prices and sizes against the brand's product record"),
}


@dataclass
class Params:
    # role -> (people, hours a day each on this collection)
    people: dict
    # step -> {role: hours of work per style}
    work: dict
    factory_days: float = 0.0
    factory_spread: float = 0.0
    # chance that a style is sent back at "review" and at "fit"
    back: dict = field(default_factory=dict)
    rework: float = 0.5
    # working day on which each style starts
    arrivals: list = field(default_factory=list)
    noise: float = 0.0
    # working days from the first day of the season to the day the store buyers come: the calendar, not a guess
    deadline: int = 55
