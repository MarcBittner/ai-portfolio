"""The count. It reads the log and the front door's list of clicks and never asks a server.

It shares no code with the servers or their hand engine: moved hands are played again by PokerKit.
"""

import hashlib

from pokerkit import Automation, NoLimitTexasHoldem

STARTING_CHIPS = 20_000
BLINDS = (100, 200)

_AUTOMATIONS = (
    Automation.ANTE_POSTING,
    Automation.BET_COLLECTION,
    Automation.BLIND_OR_STRADDLE_POSTING,
    Automation.HOLE_CARDS_SHOWING_OR_MUCKING,
    Automation.HAND_KILLING,
    Automation.CHIPS_PUSHING,
    Automation.CHIPS_PULLING,
)


def replay(start, actions, end):
    """Play one finished hand with PokerKit. Returns {seat: chips} afterwards."""
    stacks = {int(s): c for s, c in start["stacks"].items() if c > 0}
    seats = sorted(stacks)
    button = start["button"]
    order = [s for s in seats if s > button] + [s for s in seats if s <= button]
    # PokerKit seats a hand from the small blind on; heads up it puts the big blind first.
    state = NoLimitTexasHoldem.create_state(
        _AUTOMATIONS, True, 0, BLINDS, BLINDS[1], tuple(stacks[s] for s in order), len(order)
    )
    ours = order if len(order) > 2 else [order[-1], order[0]]
    deck = end["deck"]
    holes = {seat: "".join(deck[2 * i : 2 * i + 2]) for i, seat in enumerate(ours)}
    for seat in order:
        state.deal_hole(holes[seat])
    board = deck[2 * len(order) :][:5]
    dealt = 0

    def deal_due_streets():
        nonlocal dealt
        while state.can_burn_card():
            state.burn_card("??")
            count = 3 if dealt == 0 else 1
            state.deal_board("".join(board[dealt : dealt + count]))
            dealt += count

    for action in actions:
        deal_due_streets()
        if action["action"] == "fold":
            state.fold()
        elif action["action"] == "raise":
            state.complete_bet_or_raise_to(action["amount"])
        else:
            state.check_or_call()
    deal_due_streets()
    # Facing only all-in players with nothing to call, PokerKit still asks for the one check nobody can refuse.
    alone = sum(1 for live, chips in zip(state.statuses, state.stacks) if live and chips) == 1
    if state.actor_index is not None and not state.checking_or_calling_amount and alone:
        state.check_or_call()
        deal_due_streets()
    if state.status:
        raise ValueError("the log ends before the hand does")
    return dict(zip(order, state.stacks))


class Hands:
    """The hands found in the log, for replaying."""

    def __init__(self, records):
        self.found = {}
        for r in records:
            if r["kind"] in ("start", "act", "end"):
                hand = self.found.setdefault((r["tbl"], r["hand_no"]), {"start": None, "acts": [], "end": None})
                if r["kind"] == "act":
                    hand["acts"].append(r["data"])
                else:
                    hand[r["kind"]] = r["data"]

    def check(self, tbl, hand_no):
        """True when PokerKit ends the hand with the same chips for each seat as the log does."""
        hand = self.found.get((tbl, hand_no))
        if not hand or not hand["start"] or not hand["end"]:
            return False
        try:
            after = replay(hand["start"], hand["acts"], hand["end"])
        except (ValueError, IndexError, KeyError):
            return False
        logged = {int(s): c for s, c in hand["end"]["stacks"].items()}
        return all(logged.get(seat) == chips for seat, chips in after.items())


def count(records, clicks, until=None, moved_hands=()):
    """Count chips, hands and clicks. `clicks` is the door's list of (click_id, table, stamp).

    With `until`, chips and hands are counted as they stood at that time, and clicks are the ones
    stamped by then, whenever they were written.
    """
    records = list(records)
    stacks, pots, numbers, owners, fingerprints = {}, {}, {}, {}, {}
    expected = counted = 0
    worst_chips = 0
    hand_problems, old_owner, wrong_deck = [], [], []
    written = {}
    for r in records:
        if r["click_id"] is not None:
            written[r["click_id"]] = written.get(r["click_id"], 0) + 1
        if until is not None and r["t"] > until:
            continue
        tbl, kind, data = r["tbl"], r["kind"], r["data"]
        if r["owner_no"] < owners.get(tbl, 0) or (kind == "owner" and r["owner_no"] <= owners.get(tbl, 0)):
            old_owner.append(r["seq"])
        owners[tbl] = max(owners.get(tbl, 0), r["owner_no"])
        table = stacks.setdefault(tbl, {})
        before = sum(table.values()) + pots.get(tbl, 0)
        if kind == "start":
            seen = numbers.setdefault(tbl, [])
            if r["hand_no"] != (seen[-1] if seen else 0) + 1:
                hand_problems.append((tbl, r["hand_no"]))
            seen.append(r["hand_no"])
            fingerprints[tbl, r["hand_no"]] = data["deck"]
            expected += STARTING_CHIPS * len(data["entries"])
            stacks[tbl] = table = {int(s): c for s, c in data["stacks"].items()}
            pots[tbl] = 0
            for seat, chips in data["blinds"]:
                table[seat] -= chips
                pots[tbl] += chips
        elif kind == "act":
            table[data["seat"]] -= data["put"]
            pots[tbl] += data["put"]
        elif kind == "cancel":
            stacks[tbl] = table = {int(s): c for s, c in data["stacks"].items()}
            pots[tbl] = 0
        elif kind == "end":
            stacks[tbl] = table = {int(s): c for s, c in data["stacks"].items()}
            pots[tbl] = 0
            digest = hashlib.sha256("".join(data["deck"]).encode()).hexdigest()[:24]
            if digest != fingerprints.get((tbl, r["hand_no"])):
                wrong_deck.append((tbl, r["hand_no"]))
        counted += sum(table.values()) + pots.get(tbl, 0) - before
        if abs(counted - expected) > abs(worst_chips):
            worst_chips = counted - expected

    stamped = [c for c in clicks if until is None or c[2] <= until]
    lost = [c[0] for c in stamped if not written.get(c[0])]
    doubled = [c[0] for c in stamped if written.get(c[0], 0) > 1]
    known = {c[0] for c in clicks}
    unknown = [c for c in written if c not in known]
    replayed = failed = 0
    if moved_hands:
        hands = Hands(records)
        for tbl, hand_no in moved_hands:
            replayed += 1
            failed += not hands.check(tbl, hand_no)
    return {
        "chips_expected": expected,
        "chips_counted": counted,
        "chips_off": abs(worst_chips),
        "hands_numbered": sum(max(n) for n in numbers.values() if n),
        "hands_found": sum(len(set(n)) for n in numbers.values()),
        "hand_number_faults": len(hand_problems),
        "clicks_received": len(stamped),
        "clicks_written": len(stamped) - len(lost),
        "clicks_lost": len(lost),
        "clicks_doubled": len(doubled) + len(unknown),
        "old_owner_entries": len(old_owner),
        "wrong_decks": len(wrong_deck),
        "replayed": replayed,
        "replay_failed": failed,
    }


def faults(result):
    """The names of the checks a count failed."""
    found = []
    if result["chips_off"] or result["chips_expected"] != result["chips_counted"]:
        found.append("chips")
    if result["hand_number_faults"] or result["hands_numbered"] != result["hands_found"]:
        found.append("hand numbers")
    if result["clicks_lost"] or result["clicks_doubled"]:
        found.append("clicks")
    if result["old_owner_entries"]:
        found.append("old owner")
    if result["wrong_decks"]:
        found.append("deck")
    if result["replay_failed"]:
        found.append("replay")
    return found
