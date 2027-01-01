"""The three made-up clients, their versions and their own rules."""
from dataclasses import dataclass

from .rule import Rule


@dataclass(frozen=True)
class Client:
    key: str
    who: str
    tool: str
    versions: tuple[str, ...]  # oldest first; the last two are the running one and the new one
    rule: Rule
    names: dict  # kind of case -> how the client says it
    section: dict  # kind of case -> the prompt section that governs it

    @property
    def running(self) -> str:
        return self.versions[-2]

    @property
    def new(self) -> str:
        return self.versions[-1]


CLIENTS = (
    Client(
        "claims", "Freight firm", "Claims sorter",
        ("claims-v1", "claims-v2", "claims-v3", "claims-v4"), Rule(may_break=3, never="dangerous goods"),
        {"small damage, papers complete": "small damage with papers", "papers missing": "papers missing",
         "large claim": "large claims", "reported late": "claims reported late",
         "dangerous goods": "dangerous goods", "own depot load": "loads from our own depot"},
        {"small damage, papers complete": "Money", "large claim": "Money", "papers missing": "Papers",
         "reported late": "Late notice", "dangerous goods": "Dangerous goods"},
    ),
    Client(
        "letters", "Hospital group", "Appointment letter writer", ("letters-v1", "letters-v2"),
        Rule(may_break=1, never="fasting"),
        {"fasting": "bookings that need fasting", "other preparation": "bookings with other preparation",
         "no preparation": "bookings with no preparation"}, {},
    ),
    Client(
        "parts", "Equipment maker", "Spare part finder", ("parts-v1", "parts-v2"),
        Rule(may_break=3, never="safety part"),
        {"safety part": "safety parts", "wear part": "wear parts", "old number quoted": "old part number quoted",
         "wide machine": "wide machines", "unclear fault": "unclear faults"}, {},
    ),
)
BY_KEY = {c.key: c for c in CLIENTS}
