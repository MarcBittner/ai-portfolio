"""Runs a small BFT chain, one voting round per tick, and lets the old signer come back at every moment.

It knows nothing about the gate. Two copies of one key each follow the protocol correctly and each refuse to
contradict themselves; what is counted is whether together they sign two different votes for one height, round and step."""
import math
from dataclasses import dataclass, field
from datetime import timedelta

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .evidence import BAD, NAMES, Facts, read, stamp
from .gate import decide_facts

NIL = "nil"
OTHERS = 5
CELLS = 30
STEPS = {1: "proposal", 2: "prevote", 3: "precommit"}


class Refused(Exception):
    pass


@dataclass(frozen=True)
class Vote:
    height: int
    round: int
    step: int
    block: str
    signer: str
    text: str
    signature: str
    tick: int = 0


class Signer:
    """The guard every validator signer has: never sign at or below the last height, round and step."""

    def __init__(self, who: str, mark: tuple | None = None, chain_id: str = "t", key: Ed25519PrivateKey | None = None):
        self.who, self.chain_id, self.key = who, chain_id, key
        self.last = tuple(mark[:3]) if mark else (0, 0, 0)
        self.block = mark[3] if mark and len(mark) > 3 else None

    def sign(self, height: int, round_: int, step: int, block: str, tick: int = 0) -> Vote:
        at = (height, round_, step)
        if at < self.last or (at == self.last and block != self.block):
            raise Refused(f"last signed {self.last}")
        self.last, self.block = at, block
        text = f"{STEPS[step]} height={height} round={round_} block={block} chain={self.chain_id}"
        return Vote(*at, block, self.who, text, self.key.sign(text.encode()).hex() if self.key else "", tick)


@dataclass
class Net:
    chain_id: str
    v: float
    online: float
    missing: float
    tip: int

    @property
    def total(self):
        return self.v + self.online + self.missing

    def most(self, power: float) -> bool:
        return 3 * power > 2 * self.total + 1e-9


@dataclass
class Old:
    last_height: int
    heal: int | None = None          # tick at which it reaches the chain again
    lease_end: int | None = None     # it refuses to sign from this tick on
    dead_from: int | None = None
    last_vote: tuple | None = None   # height, round, step, block it signed before it was lost


@dataclass
class Standby:
    start: int
    mark: tuple | str | None  # None: empty state, "skip": two above the tip at the start,
    # "file": the old signer's own last vote at the start, tuple: a given state
    late: bool                # the first proposal reaches it too late


@dataclass
class Result:
    outcome: str = "clean"
    conflict: tuple = ()
    same_heights: list = field(default_factory=list)
    tip: int = 0


def run(net: Net, old: Old, standby: Standby, key: Ed25519PrivateKey | None = None) -> Result:
    slots = 1 + OTHERS + (1 if net.missing > 0 else 0)
    last = old.last_vote or (old.last_height + 1, 0, 2, NIL)  # cut off: it saw no proposal and voted nil
    signer_old = Signer("old", last, net.chain_id, key)
    signer_new = None
    ledger: dict = {}
    result = Result()
    votes: dict = {}
    proposals: dict = {}
    valid: dict = {}
    back = old.heal + 1 if old.heal is not None else None  # one tick to catch up

    def record(vote: Vote):
        earlier = ledger.setdefault((vote.height, vote.round, vote.step), vote)
        if earlier.block != vote.block and vote.step > 1:
            result.outcome, result.conflict = "double", (earlier, vote)
        votes.setdefault((vote.height, vote.round, vote.step), {}).setdefault("v", vote.block)

    def tally(at: tuple, target: str, live: list, own: dict, late_signer, tick: int) -> str:
        """The block with more than two thirds, NIL when no block has it, "" while too few have voted."""
        box = votes.setdefault(at, {})
        box.setdefault("others", target)
        for s in live:
            block = NIL if s is late_signer else own.get(s.who, target)
            try:
                record(s.sign(*at, block, tick))
            except Refused:
                continue
            if result.conflict:
                return ""
        power: dict = {}
        for who, block in box.items():
            power[block] = power.get(block, 0) + (net.online if who == "others" else net.v)
        best = max(power, key=power.get)
        return best if net.most(power[best]) else (NIL if net.most(sum(power.values())) else "")

    # The vote signed before the loss exists, whether or not the others received it.
    if last[2] > 1:
        first = Signer("old", None, net.chain_id, key).sign(*last, tick=-1)
        if last[3] != NIL:
            record(first)
            proposals[last[:2]] = last[3]
        else:
            ledger[last[:3]] = first

    events = [standby.start] + ([back] if back is not None else [])
    end = max(events) + 2 * slots + 2
    tip, tick = net.tip, 0
    if net.most(net.online):  # the chain moves by itself, so the quiet stretch before both are live is skipped
        tick = max(0, max(events) - 2 * slots - 1)
        tip += tick
    joined, first_tip, r = -1, tip, last[1] if last[0] == tip + 1 and last[3] != NIL else 0

    while tick < end:
        h = tip + 1
        live = []
        if tick >= standby.start:
            if signer_new is None:
                mark = {"skip": (tip + 2, 0, 0), "file": (*signer_old.last, signer_old.block)}.get(standby.mark, standby.mark) \
                    if isinstance(standby.mark, str) else standby.mark
                signer_new, joined = Signer("standby", mark, net.chain_id, key), tick
                if signer_new.block and signer_new.last[2] > 1:  # the log copied with the state holds that vote: send it again
                    votes.setdefault(signer_new.last, {}).setdefault("v", signer_new.block)
            live.append(signer_new)
        if back is not None and tick >= back and (old.lease_end is None or tick < old.lease_end) \
                and (old.dead_from is None or tick < old.dead_from):
            live.append(signer_old)

        own: dict = {}
        turn = (h + r) % slots
        if (h, r) not in proposals and 1 <= turn <= OTHERS:
            proposals[h, r] = valid.get(h) or f"{h}-{r}"
        elif (h, r) not in proposals and turn == 0:
            for s in live:
                block = valid.get(h) or f"{h}-{r}-by-{s.who}"
                try:
                    s.sign(h, r, 1, block, tick)
                    own[s.who] = block
                except Refused:
                    pass
        shown = proposals.get((h, r)) or next(iter(own.values()), NIL)

        late_signer = signer_new if standby.late and tick == joined else None
        polka = tally((h, r, 2), shown, live, own, late_signer, tick)
        if polka:
            if polka != NIL:
                valid[h] = polka
            decided = tally((h, r, 3), polka, live, {}, None, tick)
        if result.conflict:
            break
        if polka and decided:
            if decided != NIL:
                if len(live) == 2 and signer_old.last[0] == signer_new.last[0] == h:
                    result.same_heights.append(h)
                tip, r = h, 0
            else:
                r += 1
        tick += 1
    result.tip = tip
    if not result.conflict and tip == first_tip:
        result.outcome = "halted"
    return result


def example(f: Facts, net: Net, plan: dict, cell: int, late: bool, tick_s: float) -> dict:
    key = Ed25519PrivateKey.generate()
    old, standby = plan["make"](cell, late)
    r = run(net, old, standby, key)
    a, b = r.conflict

    def at(tick):
        return stamp(f.now + timedelta(seconds=tick * tick_s))[11:19]
    story = []
    if old.heal is not None:
        moments = [(standby.start, "The standby starts signing."),
                   (old.heal, "The old host reaches the chain again and catches up.")]
        story = [{"at": at(t), "text": x} for t, x in sorted(moments, key=lambda m: m[0])]
    else:
        story = [{"at": "earlier", "text": f"The old host signed its vote for block {a.height:,} and died."},
                 {"at": at(standby.start), "text": "The standby starts signing at the same block."}]
    if r.same_heights:
        n = len(r.same_heights)
        story.append({"at": "", "text": f"Both copies sign {n} block{'s' if n > 1 else ''} with the same vote. Nothing looks wrong."})
    if "-by-" in a.block + b.block:
        why = f"Block {b.height:,}: it is this validator's turn to propose. Each copy proposes its own block and votes for it."
    else:
        why = f"Block {b.height:,}: one copy saw the proposal in time and the other did not, so one votes for the block and one for nil."
    story.append({"at": at(b.tick), "text": why})
    return {"story": story, "public_key": key.public_key().public_bytes_raw().hex(),
            "votes": [{"by": "Old host" if v.signer == "old" else "Standby", "height": v.height, "round": v.round, "type": STEPS[v.step],
                       "block": v.block, "signed_text": v.text, "signature": v.signature} for v in (a, b)]}


def plans(f: Facts, d: dict, tick_s: float) -> tuple[list[dict], str, int]:
    net, now = d["network"], f.now
    last = net["last_signed"]

    def ticks(t, up=True):
        return max(0, (math.ceil if up else math.floor)((t - now).total_seconds() / tick_s))

    if d["fenced_at"]:
        lost = (last + 1, 0, 2, f"{last + 1}-0")
        state = f.old_state
        usable = d["start_state"] is not None and net["needs_this_validator"]
        if state:
            block = NIL if state["step"] == 0 else f"{state['height']}-{state['round']}"
            lost = (int(state["height"]), state["round"], state["step"], block)
            if state["step"] < 2:
                lost = (last, 0, 3, f"{last}-0")

        def dead(mark):
            return lambda i, late: (Old(last, dead_from=0, last_vote=lost), Standby(i, mark, late))
        go = d["start_state"]
        fixed = (int(go["height"]), 0, 0) if go and not usable else "skip"
        rows = [{"id": "none", "label": "Start with an empty signer state", "make": dead(None), "gate": False},
                {"id": "skip", "label": "Start two blocks above the last one", "make": dead(fixed),
                 "gate": not net["needs_this_validator"]}]
        if usable:
            rows.append({"id": "gate", "label": "Continue from the old host's state file and log", "gate": True,
                         "make": dead((int(state["height"]), state["round"], state["step"], lost[3]))})
        return rows, "standby starts", 1

    lease = f.lease if f.lease and f.lease["in_signer"] and f.lease["key"] == f.validator and f.policy else None
    skew = timedelta(seconds=math.ceil(f.policy["skew"])) if f.policy else timedelta()
    mine = f.host.get(f.kube["instance"]) if f.host and f.kube else None
    impaired = bool(mine and mine["system"] == "impaired")
    end = ticks(lease["ends"] + skew) if lease else None
    bound = end if lease and not lease["open"] else None
    minute = ticks(now + timedelta(seconds=60))
    span = (end if lease else minute) + ticks(now + timedelta(seconds=90))
    step = max(1, math.ceil(span / CELLS))

    # On a chain that cannot move without this vote, the plan must also carry over the old signer's last vote.
    mark = "file" if net["needs_this_validator"] and last == net["tip"] else "skip"
    carry = ", with its state file and log" if mark == "file" else ""

    def alive(start, lease_end=None, dead_from=None):
        return lambda i, late: (Old(last, heal=i * step, lease_end=lease_end, dead_from=dead_from), Standby(start, mark, late))
    rows = [{"id": "now", "label": "Start the standby now", "make": alive(0, bound), "gate": False}]
    if impaired:
        rows.append({"id": "blind-stop", "label": "Order the stop, start without seeing it stopped", "make": alive(minute, bound), "gate": False})
    if lease:
        if lease["open"]:
            rows.append({"id": "wait-open", "label": "Wait out the lease, renewals left open", "make": alive(end), "gate": False})
        first = "" if not lease["open"] else "Close renewals, "
        rows.append({"id": "no-margin", "label": f"{first}start the second the lease ends".capitalize(),
                     "make": alive(ticks(lease["ends"], False), end), "gate": False})
        rows.append({"id": "gate", "label": f"{first}start after lease and clock margin{carry}".capitalize(), "make": alive(end, end), "gate": True})
    else:
        if f.lease and f.lease["key"] == f.validator and not f.lease["in_signer"]:
            rows.append({"id": "key-service", "label": "Trust the revoked grant and the ended lease",
                         "make": alive(ticks(f.lease["ends"] + skew)), "gate": False})
        rows.append({"id": "gate", "label": f"Stop the host, see it stopped, then start{carry}",
                     "make": alive(minute + 1, dead_from=minute), "gate": True})
    return rows, "old host comes back", step


def rehearse(bundle: dict) -> dict:
    try:
        f = read(bundle)
    except BAD as e:
        raise ValueError(f"The clock or validator name cannot be read: {e}") from None
    d = decide_facts(f)
    n = d["network"]
    if not n:
        missing = next(k for k in ("status", "metrics") if k in f.problems)
        raise ValueError(f"The rehearsal needs the chain's height and voting power. {NAMES[missing]}: {f.problems[missing]}")
    if d["fenced_at"] and f.at["status"] < f.now - timedelta(seconds=120):
        raise ValueError("The chain height is more than two minutes old. Read the evidence again first.")
    longest = (f.lease["ends"] - f.now).total_seconds() if f.lease else 0
    tick_s = max(n["block_s"], longest / 600)
    chain_id = next(iter(f.status["sentries"].values()))["network"]
    net = Net(chain_id, n["power"], n["online"], n["total"] - n["power"] - n["online"], n["tip"])
    rows, axis, step = plans(f, d, tick_s)
    out = []
    for p in rows:
        cells, shown = [], None
        for i in range(CELLS):
            seen = []
            for late in (False, True):
                old, standby = p["make"](i, late)
                seen.append(run(net, old, standby).outcome)
                # Show a case without a late proposal when there is one, a little into the outage.
                if seen[-1] == "double" and (shown is None or (not late and (shown[1] or shown[0] < 3))):
                    shown = (i, late)
            cells.append(next(x for x in ("double", "halted", "clean") if x in seen))
        out.append({"id": p["id"], "label": p["label"], "gate": p["gate"], "cells": cells, "total": CELLS,
                    "bad": cells.count("double"), "halted": cells.count("halted"),
                    "example": example(f, net, p, *shown, tick_s) if shown else None})
    return {"rows": out, "axis": axis, "step_s": round(step * tick_s, 3), "round_s": round(tick_s, 3), "runs": len(rows) * CELLS * 2}
