"""Change board rules: what may move, what may be removed, how fast the squad ships."""

from dataclasses import dataclass, field

STATUSES = ["backlog", "doing", "review", "shipped"]
KINDS = ["feature", "redesign", "removal", "bug"]


class RuleError(Exception):
    def __init__(self, message: str, blockers: list[str] | None = None):
        super().__init__(message)
        self.message = message
        self.blockers = blockers or []


@dataclass
class Feature:
    id: str
    name: str
    needs: list[str] = field(default_factory=list)
    live: bool = True
    version: int = 1
    open_bugs: int = 0


@dataclass
class Item:
    id: int
    kind: str
    title: str
    target: str
    points: int
    status: str = "backlog"
    tests: list[str] = field(default_factory=list)


SEED_FEATURES = [
    Feature("calendar", "Booking calendar"),
    Feature("waitlist", "Waitlist", needs=["calendar"]),
    Feature("sms", "SMS reminders", needs=["calendar"]),
    Feature("digest", "Reminder digest email", needs=["sms"]),
    Feature("donate", "Donation checkout", needs=["calendar"]),
    Feature("csv", "Legacy CSV export"),
]
SEED_ITEMS = [
    (1, "bug", "Double booking when two people click the last slot", "calendar", 3, "doing"),
    (2, "removal", "Retire the legacy CSV export", "csv", 2, "backlog"),
    (3, "removal", "Retire SMS reminders (email only)", "sms", 3, "backlog"),
    (4, "redesign", "Simplify the donation form to one step", "donate", 5, "backlog"),
    (5, "feature", "Group bookings for school trips", "calendar", 8, "backlog"),
    (6, "bug", "Waitlist email sends twice", "waitlist", 2, "review"),
]
SEED_VELOCITY = [5, 8, 3, 6, 7, 0]


class Board:
    def __init__(self) -> None:
        self.features = {f.id: Feature(f.id, f.name, list(f.needs)) for f in SEED_FEATURES}
        self.features["calendar"].open_bugs = 1
        self.features["waitlist"].open_bugs = 1
        self.items = {i[0]: Item(*i) for i in SEED_ITEMS}
        self.items[6].tests = ["test_waitlist_sends_once"]
        self.history = list(SEED_VELOCITY)
        self.today = 0
        self.next_id = 7

    def dependents(self, feature_id: str) -> list[str]:
        return [f.name for f in self.features.values() if f.live and feature_id in f.needs and f.id != feature_id]

    def removal_blockers(self, item: Item) -> list[str]:
        covered = {
            i.target for i in self.items.values() if i.kind == "removal" and i.status in ("review", "shipped") and i.id != item.id
        }
        return [f.name for f in self.features.values() if f.live and item.target in f.needs and f.id not in covered]

    def add(self, kind: str, title: str, target: str, points: int) -> Item:
        if kind not in KINDS:
            raise RuleError(f"Unknown kind {kind}")
        if kind != "feature" and target not in self.features:
            raise RuleError(f"{target} is not a feature of this product")
        if kind == "feature" and target not in self.features:
            self.features[target] = Feature(target, title)
            self.features[target].live = False
        item = Item(self.next_id, kind, title, target, points)
        self.items[item.id] = item
        self.next_id += 1
        return item

    def add_test(self, item_id: int, name: str) -> Item:
        item = self._get(item_id)
        item.tests.append(name)
        return item

    def move(self, item_id: int, to: str) -> Item:
        item = self._get(item_id)
        if to not in STATUSES:
            raise RuleError(f"Unknown column {to}")
        if STATUSES.index(to) > STATUSES.index(item.status) + 1:
            raise RuleError(f"Move one column at a time: {item.status} to {STATUSES[STATUSES.index(item.status) + 1]} first")
        if STATUSES.index(to) < STATUSES.index(item.status):
            item.status = to
            return item
        if item.kind == "removal" and to == "doing":
            blockers = self.removal_blockers(item)
            if blockers:
                raise RuleError(f"Cannot remove {self.features[item.target].name}: still needed by {', '.join(blockers)}", blockers)
        if to == "review" and item.kind in ("bug", "feature", "redesign") and not item.tests:
            what = "regression test" if item.kind == "bug" else "test"
            raise RuleError(f"A {item.kind} needs a {what} named before review")
        if to == "shipped":
            self._ship(item)
        item.status = to
        return item

    def _ship(self, item: Item) -> None:
        feature = self.features[item.target]
        if item.kind == "feature":
            feature.live = True
        elif item.kind == "redesign":
            feature.version += 1
        elif item.kind == "removal":
            feature.live = False
        elif item.kind == "bug":
            feature.open_bugs = max(0, feature.open_bugs - 1)
        self.history[-1] += item.points

    def next_day(self) -> None:
        self.history.append(0)
        self.history = self.history[-7:]

    def velocity(self) -> dict:
        done_days = self.history[:-1] or [0]
        per_day = sum(done_days) / len(done_days)
        remaining = sum(i.points for i in self.items.values() if i.status != "shipped")
        days = round(remaining / per_day, 1) if per_day else None
        return {"history": self.history, "per_day": round(per_day, 1), "remaining": remaining, "days_to_clear": days}

    def _get(self, item_id: int) -> Item:
        if item_id not in self.items:
            raise RuleError(f"No item {item_id}")
        return self.items[item_id]

    def _card_blockers(self, item: Item) -> list[str]:
        return self.removal_blockers(item) if item.kind == "removal" and item.status == "backlog" else []

    def snapshot(self) -> dict:
        return {
            "columns": STATUSES,
            "items": [vars(i) | {"blockers": self._card_blockers(i)} for i in self.items.values()],
            "features": [vars(f) | {"dependents": self.dependents(f.id)} for f in self.features.values()],
            "velocity": self.velocity(),
        }
