"""Replay partner events under an identity rule: which phone does each event belong to?"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Event:
    id: str
    at: str
    partner: str
    kind: str
    imei: str
    read: str = "electronic"
    old_imei: str | None = None
    result: str = ""
    amount: float = 0.0


@dataclass(frozen=True)
class Rule:
    """All three off is the live rule: same IMEI, same phone."""

    follow_repairs: bool = True
    label_is_housing: bool = True
    hold_bad_digit: bool = True


@dataclass
class Resolution:
    record: dict[str, str] = field(default_factory=dict)
    held: dict[str, str] = field(default_factory=dict)
    why: dict[str, str] = field(default_factory=dict)
    contradictions: dict[str, str] = field(default_factory=dict)


def valid_imei(imei: str) -> bool:
    if len(imei) != 15 or not (imei.isascii() and imei.isdigit()):
        return False
    total = 0
    for i, ch in enumerate(imei):
        d = int(ch) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def in_order(events: list[Event]) -> list[Event]:
    return sorted(events, key=lambda e: e.at)


class _Replay:
    def __init__(self, rule: Rule):
        self.rule = rule
        self.out = Resolution()
        self.board: dict[str, str] = {}  # IMEI -> record whose housing holds that board now
        self.label: dict[str, str] = {}  # IMEI -> record whose housing has that sticker
        self.known: set[str] = set()
        self.scrapped: set[str] = set()

    def open(self, ev: Event, imei: str) -> tuple[str, str]:
        rec = f"R-{ev.id}"
        self.board[imei] = rec
        self.label.setdefault(imei, rec)
        if not valid_imei(imei):
            self.out.contradictions[ev.id] = "A record was opened for an IMEI with a wrong check digit."
        elif imei in self.known:
            self.out.contradictions[ev.id] = "A second record was opened for an IMEI the log already knew."
        return rec, "First sight of this IMEI, so a new record."

    def find(self, ev: Event) -> tuple[str, str] | None:
        x = ev.imei
        if self.rule.label_is_housing and ev.read == "label" and x in self.label:
            return self.label[x], "The sticker names the housing, whatever board is inside."
        if x in self.board:
            return self.board[x], "The board with this IMEI is in this phone."
        if self.rule.follow_repairs and self.rule.label_is_housing and x in self.known:
            self.out.held[ev.id] = "This board had left its phone, and no repair says where it went."
            return None
        return self.open(ev, x)

    def repair(self, ev: Event) -> tuple[str, str] | None:
        old, new = ev.old_imei or "", ev.imei
        if not self.rule.follow_repairs:
            if old in self.board:
                return self.board[old], "Filed under the IMEI that was taken out."
            return self.open(ev, old)
        if old not in self.board and old in self.known:
            self.out.held[ev.id] = "The board this repair takes out had already left its phone."
            return None
        rec = self.board.get(old) or self.open(ev, old)[0]
        home = self.label.get(old)
        if (self.rule.label_is_housing and home and home != rec and home not in self.scrapped
                and home not in self.board.values()):
            self.out.held[ev.id] = "This repair could mean two housings: one lost this board, one received it."
            return None
        del self.board[old]
        self.board[new] = rec
        return rec, "The repair moves this phone to its new board."

    def step(self, ev: Event) -> None:
        imeis = [i for i in (ev.imei, ev.old_imei) if i]
        if self.rule.hold_bad_digit and not all(map(valid_imei, imeis)):
            self.out.held[ev.id] = "The IMEI fails its check digit, so it was misread or mistyped."
            return
        found = self.repair(ev) if ev.kind == "repair" else self.find(ev)
        self.known.update(imeis)
        if found is None:
            return
        rec, self.out.why[ev.id] = found
        self.out.record[ev.id] = rec
        if rec in self.scrapped:
            self.out.contradictions.setdefault(ev.id, "This record goes on after its phone was dismantled.")
        if ev.kind == "scrap":
            self.scrapped.add(rec)


def resolve(events: list[Event], rule: Rule) -> Resolution:
    replay = _Replay(rule)
    for ev in in_order(events):
        replay.step(ev)
    return replay.out
