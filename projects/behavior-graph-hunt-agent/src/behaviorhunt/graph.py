"""The behavior graph: who touches what, when, and how much, learned from events before a cut-off day."""

from collections import defaultdict
from dataclasses import dataclass, field

from .world import Event, team_of


@dataclass
class Edge:
    first_day: int
    last_day: int
    count: int = 0


@dataclass
class Baseline:
    edges: dict = field(default_factory=dict)
    hours: dict = field(default_factory=lambda: defaultdict(set))
    countries: dict = field(default_factory=lambda: defaultdict(set))
    devices: dict = field(default_factory=lambda: defaultdict(set))
    daily_mb: dict = field(default_factory=lambda: defaultdict(int))

    def add(self, e: Event) -> None:
        edge = self.edges.setdefault((e.user, e.action, e.target), Edge(e.day, e.day))
        edge.count += 1
        edge.last_day = max(edge.last_day, e.day)
        self.hours[e.user].add(e.hour)
        self.countries[e.user].add(e.country)
        self.devices[e.user].add(e.device)
        self.daily_mb[(e.user, e.day)] += e.mb

    def knows(self, user: str, action: str, target: str) -> bool:
        return (user, action, target) in self.edges

    def peers_with(self, user: str, action: str, target: str) -> list[str]:
        team = team_of(user)
        return sorted({u for (u, a, t) in self.edges if a == action and t == target and u != user and team_of(u) == team})

    def usual_hour(self, user: str, hour: int) -> bool:
        return any(abs(hour - h) <= 1 for h in self.hours[user])

    def peak_mb(self, user: str) -> int:
        return max((mb for (u, _), mb in self.daily_mb.items() if u == user), default=0)


def learn(events: list[Event], before_day: int, accepted: frozenset = frozenset()) -> Baseline:
    """Events an analyst accepted as expected join the baseline whatever their day."""
    base = Baseline()
    for e in events:
        if e.day < before_day or e.user in accepted:
            base.add(e)
    return base
