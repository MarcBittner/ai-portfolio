"""Invented design prompts and two solutions each. Rooms are (name, x, y, w, d) in millimetres."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Door:
    a: str
    b: str
    x: int
    y: int
    width: int


@dataclass(frozen=True)
class Window:
    room: str
    x: int
    y: int
    width: int
    height: int = 1200


@dataclass(frozen=True)
class Solution:
    rooms: tuple
    doors: tuple
    windows: tuple


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    prompt: str
    required: tuple
    barrier_free: bool
    a: Solution
    b: Solution
    preferred: str
    why: str


OUT = "Outside"

TASKS = (
    Task(
        "accessible-suite",
        "Barrier-free one-bedroom suite",
        "Lay out a barrier-free one-bedroom suite of about 55 m2: living/kitchen, bedroom, "
        "bathroom and storage, entered from a public corridor. A wheelchair user must be able "
        "to reach and turn in every room.",
        ("Living", "Bedroom", "Bathroom", "Storage"),
        True,
        Solution(
            (("Living", 0, 0, 5000, 6000), ("Bedroom", 5000, 0, 4000, 3600),
             ("Bathroom", 5000, 3600, 2500, 2400), ("Storage", 7500, 3600, 1500, 2400)),
            (Door(OUT, "Living", 0, 3000, 950), Door("Living", "Bedroom", 5000, 1800, 900),
             Door("Living", "Bathroom", 5000, 4800, 900), Door("Bathroom", "Storage", 7500, 4800, 750)),
            (Window("Living", 2500, 0, 2800, 1500), Window("Bedroom", 7000, 0, 1500)),
        ),
        Solution(
            (("Living", 0, 0, 5600, 6000), ("Bedroom", 5600, 0, 3400, 3900),
             ("Bathroom", 5600, 3900, 1400, 2100), ("Storage", 7000, 3900, 2000, 2100)),
            (Door(OUT, "Living", 0, 3000, 950), Door("Living", "Bedroom", 5600, 2000, 760),
             Door("Living", "Bathroom", 5600, 4900, 760), Door("Bedroom", "Storage", 8000, 3900, 900)),
            (Window("Living", 2800, 0, 2800, 1500), Window("Bedroom", 7300, 0, 700, 600)),
        ),
        "a",
        "A keeps 860 mm clear doors and a bathroom with room to turn; B's bathroom and bedroom door "
        "fail the barrier-free intent of the prompt.",
    ),
    Task(
        "laneway-house",
        "Two-bedroom laneway house",
        "Design a single-storey laneway house of about 70 m2 with two bedrooms, a living/kitchen "
        "area and one bathroom. Every bedroom needs daylight and a way out that does not pass "
        "through another bedroom.",
        ("Living", "Bedroom 1", "Bedroom 2", "Bathroom"),
        False,
        Solution(
            (("Living", 0, 0, 5000, 7000), ("Bedroom 1", 5000, 0, 5000, 2800),
             ("Bathroom", 5000, 2800, 2200, 1600), ("Bedroom 2", 7200, 2800, 2800, 4200),
             ("Storage", 5000, 4400, 2200, 2600)),
            (Door(OUT, "Living", 0, 3500, 900), Door("Living", "Bedroom 1", 5000, 1400, 810),
             Door("Living", "Bathroom", 5000, 3600, 810), Door("Bedroom 1", "Bedroom 2", 8000, 2800, 810),
             Door("Living", "Storage", 5000, 5700, 810)),
            (Window("Living", 2500, 0, 2400, 1500), Window("Bedroom 1", 8000, 0, 1500),
             Window("Bedroom 2", 10000, 5000, 1200)),
        ),
        Solution(
            (("Living", 0, 0, 5000, 7000), ("Bedroom 1", 5000, 0, 5000, 3000),
             ("Bathroom", 5000, 3000, 2200, 1800), ("Bedroom 2", 5000, 4800, 5000, 2200),
             ("Storage", 7200, 3000, 2800, 1800)),
            (Door(OUT, "Living", 0, 3500, 900), Door("Living", "Bedroom 1", 5000, 1500, 810),
             Door("Living", "Bathroom", 5000, 3900, 810), Door("Living", "Bedroom 2", 5000, 5900, 810),
             Door("Bedroom 2", "Storage", 8500, 4800, 750)),
            (Window("Living", 2500, 0, 2400, 1500), Window("Bedroom 1", 10000, 1500, 1500),
             Window("Bedroom 2", 10000, 5900, 1200)),
        ),
        "b",
        "B reaches both bedrooms from the living area. A reaches Bedroom 2 only through Bedroom 1, "
        "which the prompt rules out.",
    ),
)

BY_ID = {t.id: t for t in TASKS}
