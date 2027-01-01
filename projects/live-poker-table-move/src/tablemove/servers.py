"""What one game server does with a table. It keeps the table in memory; the log is the truth."""

from .cards import fingerprint, shuffled
from .engine import BIG_BLIND, SMALL_BLIND, Hand
from .log import DuplicateClick

STARTING_CHIPS = 20_000
TURN_CLOCK = 60.0  # seconds a player has, from the moment the turn is on the table
SEATS = range(1, 10)


class Table:
    def __init__(self, tbl, owner_no):
        self.tbl, self.owner_no = tbl, owner_no
        self.hand_no, self.button = 0, 9
        self.stacks = dict.fromkeys(SEATS, 0)
        self.hand = None
        self.turn_since = 0.0


def deal(log, table, t, rng, late_entry):
    """Write the deck and the start of the next hand, then deal it. False when too few players are left."""
    stacks = dict(table.stacks)
    entries = [s for s in SEATS if not stacks[s]] if late_entry else []
    for seat in entries:
        stacks[seat] = STARTING_CHIPS
    playing = {s: c for s, c in stacks.items() if c}
    if len(playing) < 2:
        return False
    seats = sorted(playing)
    button = next((s for s in seats if s > table.button), seats[0])
    hand_no = table.hand_no + 1
    deck = shuffled(rng)
    # The order of the deck is written down before anybody sees a card.
    log.put_deck(table.tbl, hand_no, deck)
    hand = Hand(playing, button, deck)
    blinds = [[seat, hand.total[seat]] for seat in hand.order[:2]]
    log.append(
        table.tbl, table.owner_no, hand_no, "start", t,
        {"button": button, "stacks": stacks, "entries": entries, "blinds": blinds, "deck": fingerprint(deck)},
    )
    table.hand_no, table.button, table.stacks, table.hand = hand_no, button, stacks, hand
    table.turn_since = t
    if hand.done:
        _finish(log, table, t)
    return True


def act(log, table, seat, action, amount, t, click_id=None, stamp=None):
    """Write an action and only then apply it. A refused write leaves the table as it was.

    `t` is when the server gets to it; `stamp` is when the click reached the front door, and only
    that is held against the player's clock.
    """
    # Asked first: a click sent again may arrive when it is that seat's turn once more.
    if click_id is not None and log.has_click(click_id):
        raise DuplicateClick(click_id)
    if stamp is not None and stamp - table.turn_since > TURN_CLOCK:
        log.append(table.tbl, table.owner_no, table.hand_no, "refused", t,
                   {"seat": seat, "reason": "the clock had run out"}, click_id=click_id)
        action, amount, click_id = "fold" if table.hand.legal()[0] else "check", 0, None
    put = table.hand.cost(seat, action, amount)
    log.append(
        table.tbl, table.owner_no, table.hand_no, "act", t,
        {"seat": seat, "action": action, "amount": amount, "put": put}, click_id=click_id,
    )
    table.hand.apply(seat, action, amount)
    table.turn_since = t
    if table.hand.done:
        _finish(log, table, t)


def _finish(log, table, t):
    hand = table.hand
    table.stacks.update(hand.stacks)
    log.append(
        table.tbl, table.owner_no, table.hand_no, "end", t,
        {"stacks": table.stacks, "board": hand.board, "shown": hand.shown, "deck": hand.deck},
    )
    table.hand = None


def rebuild(log, tbl, owner_no):
    """Build a table again from the log: the last hand's start, then every action written since."""
    table = Table(tbl, owner_no)
    records = list(log.records(tbl, since_seq=log.last_seq(tbl, "start") - 1))
    for record in records:
        kind, data = record["kind"], record["data"]
        if kind == "start":
            table.hand_no, table.button = record["hand_no"], data["button"]
            table.stacks = {int(s): c for s, c in data["stacks"].items()}
            playing = {s: c for s, c in table.stacks.items() if c}
            table.hand = Hand(playing, table.button, log.deck(tbl, table.hand_no))
            table.turn_since = record["t"]
        elif kind == "act":
            table.hand.apply(data["seat"], data["action"], data["amount"])
            table.turn_since = record["t"]
        elif kind == "end":
            table.stacks = {int(s): c for s, c in data["stacks"].items()}
            table.hand = None
    return table, len(records)


def public_view(log, tbl, last=5):
    """What anybody may see of a table: no card of a running hand, no card that was never shown."""
    table, _ = rebuild(log, tbl, log.owner(tbl)[0])
    finished = [r for r in log.records(tbl) if r["kind"] == "end"][-last:]
    hand = table.hand
    return {
        "table": tbl,
        "server": log.owner(tbl)[1],
        "hand_no": table.hand_no,
        "button": table.button,
        "small_blind": SMALL_BLIND,
        "big_blind": BIG_BLIND,
        "stacks": hand.stacks if hand else table.stacks,
        "running": None if hand is None else {"pot": hand.pot, "board": hand.board, "to_act": hand.to_act},
        "last_hands": [
            {"hand_no": r["hand_no"], "board": r["data"]["board"], "shown": r["data"]["shown"]} for r in finished
        ],
    }
