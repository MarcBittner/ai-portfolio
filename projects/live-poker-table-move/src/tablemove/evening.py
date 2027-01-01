"""One made-up tournament evening on a simulated clock, from a fixed seed.

Four servers answer clicks one after the other. The front door stamps every click, holds it while
its table is moving and hands it to whoever owns the table. Every action is really written to the
log and every move really builds the table again from it.
"""

import heapq
import random
from typing import Literal, get_args

from . import proof, servers
from .log import DuplicateClick, Log, StaleOwner
from .plan import plan

SEED = 7
SERVERS = ("A", "B", "C", "D")


def clock(hour, minute=0):
    return hour * 3600 + minute * 60


OPENS = clock(20, 20)
CHART_FROM = clock(20, 25)
PRESS = clock(20, 40)
BREAK_FROM, BREAK_TO = clock(20, 55), clock(21, 0)
ENTRY_CLOSES = clock(21, 10)

# Made-up speeds, in seconds.
SERVICE = (0.14, 0.21)  # one click on a server
REACT = 0.5  # a player who has waited still needs this long to click
BETWEEN_HANDS = 3.0
HANDOVER = 0.3  # taking a table over ...
PER_EVENT = 0.04  # ... plus this for every entry of the running hand that is read again
ONE_AT_A_TIME = 0.5  # gap between the starts of two moves
SLOW_ANSWER = 2.0
LIVELY_THINK, CALM_THINK = 4.0, 22.0

Choice = Literal["between", "break", "now"]
CHOICES = get_args(Choice)


def tables_of_the_evening(seed=SEED):
    """{table: (server, opens at, mean seconds a player thinks)} for all 180 tables."""
    rng = random.Random(f"{seed}-tables")
    # Tables were opened in order, and server A got more of the lively ones.
    lively = set(rng.sample(range(1, 145, 4), 28)) | set(range(145, 161, 4))
    lively |= set(rng.sample([t for t in range(1, 161) if (t - 1) % 4], 6))
    out = {}
    for t in range(1, 181):
        if t <= 144:
            opens = OPENS
        elif t <= 160:
            opens = OPENS + (PRESS - OPENS) * (t - 144) / 16
        else:
            opens = PRESS + (ENTRY_CLOSES - PRESS) * (t - 160) / 21
        quick = t in lively
        out[t] = (SERVERS[(t - 1) % 4], opens, LIVELY_THINK if quick else CALM_THINK)
    return out


def planned_moves(tables, at=PRESS):
    open_now = {t: (s, 1 / think) for t, (s, opens, think) in tables.items() if opens <= at}
    coming = {s: 0.0 for s in SERVERS}
    for server, opens, _ in tables.values():
        # Players still to come are taken at the pace of an ordinary table.
        if at < opens <= at + 30 * 60:
            coming[server] += 1 / CALM_THINK
    return plan(open_now, coming, sum(SERVICE) / 2)


def choose(hand, rng):
    """What an invented player does: mostly folds and calls, now and then raises or goes all in."""
    call, lowest, highest = hand.legal()
    roll = rng.random()
    if lowest is not None:
        if roll < 0.025:
            return "raise", highest
        if roll < 0.13:
            return "raise", min(highest, lowest + rng.choice((0, 0, 200, 600, hand.pot)))
    if call:
        # Most hands are given up before the flop, as at a full table.
        return ("fold", 0) if rng.random() < (0.5 if hand.street else 0.78) else ("call", 0)
    return "check", 0


class Evening:
    def __init__(self, choice, move=True, seed=SEED, log=None):
        if choice not in CHOICES:
            raise ValueError("unknown choice")
        self.choice, self.move = choice, move
        self.tables = tables_of_the_evening(seed)
        self.log = log or Log()
        self.seed = seed
        # Each table has its own dice, so a move does not change what another table's players do.
        self.dice = {t: random.Random(f"{seed}-{t}") for t in self.tables}
        self.work = random.Random(f"{seed}-service")
        self.held_by = {s: {} for s in SERVERS}  # what each server believes it has in memory
        self.free_at = dict.fromkeys(SERVERS, 0.0)
        self.events, self.order = [], 0
        self.clicks = {}  # click id -> the front door's note of it
        self.waiting = {}  # table -> click id not yet answered
        self.last_click = {}
        self.frozen, self.to_move, self.moving_to = set(), {}, {}
        self.dealing = set()  # tables with a deal on the calendar
        self.moves, self.before, self.after = planned_moves(self.tables)
        self.moved_at, self.moved_hands, self.held = {}, [], []
        self.stale_refused = 0
        self.routes = {}  # the door's own copy of who owns which table; the log's trigger has the say

    # -- the calendar

    def at(self, t, kind, *args):
        self.order += 1
        heapq.heappush(self.events, (t, self.order, kind, args))

    def run(self):
        for tbl, (server, opens, _) in self.tables.items():
            self.at(opens + self.dice[tbl].random() * 20, "open", tbl, server)
        if self.move and self.choice != "break":
            self.at(PRESS, "press")
        if self.move and self.choice == "break":
            self.at(BREAK_FROM, "press")
        while self.events:
            t, _, kind, args = heapq.heappop(self.events)
            getattr(self, f"on_{kind}")(t, *args)
        return self

    # -- the tables

    def on_open(self, t, tbl, server):
        owner_no = self.log.open_table(tbl, server)
        self.routes[tbl] = server
        self.held_by[server][tbl] = servers.Table(tbl, owner_no)
        self.deal_later(t, tbl)

    def deal_later(self, t, tbl):
        if tbl not in self.dealing:
            self.dealing.add(tbl)
            self.at(t, "deal", tbl)

    def on_deal(self, t, tbl):
        self.dealing.discard(tbl)
        if tbl in self.frozen or t >= ENTRY_CLOSES:
            return
        if self.choice == "break" and BREAK_FROM <= t < BREAK_TO:
            return self.deal_later(BREAK_TO + self.dice[tbl].random() * 5, tbl)
        table = self.table(tbl)
        if table.hand is not None or not servers.deal(self.log, table, t, self.dice[tbl], late_entry=True):
            return
        self.after_entry(t, tbl)

    def table(self, tbl):
        return self.held_by[self.routes[tbl]][tbl]

    def after_entry(self, t, tbl):
        """Something was written for a table: either the next player is on the clock or the hand is over."""
        table = self.table(tbl)
        if table.hand is None:
            if tbl in self.to_move and (self.choice != "break" or t >= BREAK_FROM):
                self.start_move(t, tbl)
            else:
                self.deal_later(t + BETWEEN_HANDS, tbl)
            return
        dice = self.dice[tbl]
        think = self.tables[tbl][2]
        wait = dice.expovariate(1 / think) if dice.random() > 0.01 else dice.uniform(25, servers.TURN_CLOCK - 5)
        seat = table.hand.to_act
        action, amount = choose(table.hand, dice)
        stamp = max(self.last_click.get(tbl, 0) + min(wait, servers.TURN_CLOCK - 5), t + REACT * (0.5 + dice.random()))
        self.at(stamp, "click", tbl, table.hand_no, seat, action, amount)

    # -- the front door and the servers

    def on_click(self, t, tbl, hand_no, seat, action, amount):
        click_id = f"{tbl}-{len(self.clicks) + 1}"
        self.clicks[click_id] = {
            "tbl": tbl, "stamp": t, "seat": seat, "action": action, "amount": amount,
            "wait": None, "held": False, "home": self.tables[tbl][0],
        }
        self.waiting[tbl] = click_id
        self.last_click[tbl] = t
        if tbl in self.frozen:
            self.clicks[click_id]["held"] = True
        else:
            self.send(t, click_id)

    def send(self, t, click_id):
        server = self.routes[self.clicks[click_id]["tbl"]]
        done = max(self.free_at[server], t) + self.work.uniform(*SERVICE)
        self.free_at[server] = done
        self.at(done, "served", click_id, server)

    def on_served(self, t, click_id, server):
        click = self.clicks[click_id]
        tbl = click["tbl"]
        table = self.held_by[server][tbl]
        if click["wait"] is not None and server == self.routes[tbl]:
            return
        if table.hand is None or table.hand.to_act != click["seat"]:
            return
        try:
            servers.act(self.log, table, click["seat"], click["action"], click["amount"], t, click_id, click["stamp"])
        except StaleOwner:
            # The table has moved on. The door gives this click to the new owner.
            self.stale_refused += 1
            return
        except DuplicateClick:
            return
        click["wait"] = t - click["stamp"]
        self.waiting.pop(tbl, None)
        self.after_entry(t, tbl)

    # -- the move

    def on_press(self, t):
        for i, (tbl, _, target) in enumerate(self.moves):
            self.to_move[tbl] = target
            if self.choice == "now":
                self.at(t + i * ONE_AT_A_TIME, "start_move", tbl)
            elif self.table(tbl).hand is None:
                self.at(t + i * ONE_AT_A_TIME, "idle_move", tbl)

    def on_idle_move(self, t, tbl):
        if tbl in self.to_move and self.table(tbl).hand is None:
            self.start_move(t, tbl)

    def on_start_move(self, t, tbl):
        # A table whose pot was paid before its turn came has moved already.
        if tbl in self.to_move:
            self.start_move(t, tbl)

    def start_move(self, t, tbl):
        target = self.to_move.pop(tbl)
        running = self.table(tbl)
        self.frozen.add(tbl)
        if running.hand is not None:
            self.moved_hands.append((tbl, running.hand_no))
        else:
            self.moved_hands += [(tbl, n) for n in (running.hand_no, running.hand_no + 1) if n]
        self.log.take(tbl, target, t)
        self.routes[tbl] = target
        records = self.log.db.execute(
            "SELECT COUNT(*) FROM log WHERE tbl = ? AND seq >= ?", (tbl, self.log.last_seq(tbl, "start"))
        ).fetchone()[0]
        done = max(self.free_at[target], t) + HANDOVER + PER_EVENT * (records if running.hand else 0)
        self.free_at[target] = done
        self.moving_to[tbl] = target
        self.at(done, "rebuilt", tbl)

    def on_rebuilt(self, t, tbl):
        target = self.moving_to.pop(tbl)
        table, _ = servers.rebuild(self.log, tbl, self.log.owner(tbl)[0])
        self.held_by[target][tbl] = table
        self.frozen.discard(tbl)
        self.moved_at[tbl] = t
        click_id = self.waiting.get(tbl)
        if click_id is not None:
            self.held.append(click_id)
            self.send(t, click_id)
        elif table.hand is None:
            self.deal_later(t + BETWEEN_HANDS - HANDOVER, tbl)
        # Otherwise the player is still thinking and their click is already on the calendar.

    # -- what came of it

    def door_list(self):
        return [(cid, c["tbl"], c["stamp"]) for cid, c in self.clicks.items()]


def median(values):
    values = sorted(values)
    if not values:
        return None
    mid = len(values) // 2
    return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2


def result(choice, seed=SEED):
    """Run the evening and count it. Everything the page shows comes from here."""
    evening = Evening(choice, seed=seed).run()
    log = evening.log
    records = list(log.records())
    clicks = evening.door_list()
    press = BREAK_FROM if choice == "break" else PRESS
    done = max(evening.moved_at.values())
    slow = evening.moves[0][1]
    slow_clicks = [c for c in evening.clicks.values() if c["home"] == slow]

    by_minute = {}
    for c in slow_clicks:
        by_minute.setdefault(int(c["stamp"] // 60) * 60, []).append(c["wait"])
    minutes = []
    for minute in range(CHART_FROM, ENTRY_CLOSES, 60):
        waits = by_minute.get(minute, [])
        # A handful of clicks during a break says nothing about a wait.
        minutes.append(None if len(waits) < 30 else round(median(waits), 2))
    wait_before = median([c["wait"] for c in slow_clicks if press - 60 <= c["stamp"] < press])
    wait_after = median([c["wait"] for c in slow_clicks if done <= c["stamp"] < done + 300])
    over = sum(1 for c in evening.clicks.values() if c["stamp"] >= PRESS and c["wait"] > SLOW_ANSWER)
    held = [evening.clicks[c]["wait"] for c in evening.held]

    before = proof.count(records, clicks, until=press)
    after = proof.count(records, clicks, moved_hands=sorted(set(evening.moved_hands)))
    hands_dealt = sum(evening.table(tbl).hand_no for tbl in evening.routes)
    ended = sum(1 for r in records if r["kind"] == "end")
    return evening, {
        "choice": choice,
        "press": press,
        "done": done,
        "seconds_to_move": round(done - press, 1),
        "tables_moved": len(evening.moves),
        "to": sorted({to for _, _, to in evening.moves}),
        "slow": slow,
        "share_before": {s: round(v, 2) for s, v in evening.before.items()},
        "share_after": {s: round(v, 2) for s, v in evening.after.items()},
        "players_at_press": 9 * sum(1 for _, opens, _ in evening.tables.values() if opens <= PRESS),
        "wait_before": round(wait_before, 1),
        "wait_after": round(wait_after, 1),
        "slow_clicks": over,
        "held_clicks": len(held),
        "longest_held": round(max(held), 1) if held else 0,
        "hands_lost": hands_dealt - ended,
        "stale_refused": evening.stale_refused,
        "minutes": minutes,
        "chart_from": CHART_FROM,
        "before": before,
        "after": after,
        "faults": proof.faults(before) + proof.faults(after),
    }
