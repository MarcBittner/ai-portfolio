"""One hand of no-limit hold'em. Small on purpose, and compared with PokerKit in the tests."""

from .cards import strength

SMALL_BLIND, BIG_BLIND = 100, 200
STREETS = ("preflop", "flop", "turn", "river")


class Illegal(Exception):
    pass


class Hand:
    def __init__(self, stacks, button, deck):
        """stacks: {seat: chips} of the players dealt in."""
        seats = sorted(stacks)
        after = [s for s in seats if s > button] + [s for s in seats if s <= button]
        # Heads up the button posts the small blind.
        self.order = [after[-1], after[0]] if len(after) == 2 else after
        self.stacks = dict(stacks)
        self.deck = deck
        self.holes = {seat: deck[2 * i : 2 * i + 2] for i, seat in enumerate(self.order)}
        self.total = dict.fromkeys(self.order, 0)
        self.bet = dict.fromkeys(self.order, 0)
        self.folded = set()
        self.street = 0
        self.done = False
        self.shown = {}
        for seat, blind in zip(self.order, (SMALL_BLIND, BIG_BLIND)):
            self._put(seat, min(blind, self.stacks[seat]))
        # With a big blind who is all in for less, PokerKit asks the others for what was really posted.
        self.current = max(self.bet.values())
        self.last_raise = BIG_BLIND
        self.acted = {}
        self.to_act = self._next_after(self.order[1])
        if self.to_act is None:
            self._close_street()

    @property
    def board(self):
        start = 2 * len(self.order)
        shown = (0, 3, 4, 5)[self.street]
        return self.deck[start : start + shown]

    @property
    def pot(self):
        return sum(self.total.values())

    def _put(self, seat, chips):
        self.stacks[seat] -= chips
        self.bet[seat] += chips
        self.total[seat] += chips

    def _needs_to_act(self, seat):
        if seat in self.folded or not self.stacks[seat]:
            return False
        if self.bet[seat] < self.current:
            able = [s for s in self.order if s not in self.folded and self.stacks[s]]
            highest = max((self.bet[s] for s in self.order if s != seat and s not in self.folded), default=0)
            return len(able) > 1 or self.bet[seat] < highest
        others = any(s != seat and s not in self.folded and self.stacks[s] for s in self.order)
        return seat not in self.acted and others

    def _next_after(self, seat):
        start = self.order.index(seat)
        for i in range(1, len(self.order) + 1):
            candidate = self.order[(start + i) % len(self.order)]
            if self._needs_to_act(candidate):
                return candidate
        return None

    def legal(self):
        """(chips to call, lowest raise-to, highest raise-to); the raise bounds are None when no raise is open."""
        seat = self.to_act
        call = min(self.current - self.bet[seat], self.stacks[seat])
        most = self.bet[seat] + self.stacks[seat]
        # A short all-in does not open the betting again for a player who has already acted.
        reopened = seat not in self.acted or self.current - self.acted[seat] >= self.last_raise
        # No raise when nobody else could put in more than the bet already made.
        others = any(
            s != seat and s not in self.folded and self.bet[s] + self.stacks[s] > self.current for s in self.order
        )
        if most <= self.current or not reopened or not others:
            return call, None, None
        return call, min(self.current + self.last_raise, most), most

    def cost(self, seat, action, amount=0):
        """The chips an action would move into the pot. Raises Illegal and changes nothing."""
        if self.done or seat != self.to_act:
            raise Illegal("not this seat's turn")
        call, lowest, highest = self.legal()
        if action == "fold":
            return 0
        if action == "check":
            if call:
                raise Illegal("there is a bet to call")
            return 0
        if action == "call":
            return call
        if action == "raise":
            if lowest is None or not lowest <= amount <= highest:
                raise Illegal("that raise is not allowed")
            return amount - self.bet[seat]
        raise Illegal("no such action")

    def apply(self, seat, action, amount=0):
        """Carry out an action and return the chips it moved into the pot."""
        put = self.cost(seat, action, amount)
        if action == "fold":
            self.folded.add(seat)
        self._put(seat, put)
        if action == "raise":
            if amount - self.current >= self.last_raise:
                self.last_raise = amount - self.current
            self.current = amount
        self.acted[seat] = self.current
        if len(self.order) - len(self.folded) == 1:
            self._finish()
        else:
            self.to_act = self._next_after(seat)
            if self.to_act is None:
                self._close_street()
        return put

    def _close_street(self):
        able = [s for s in self.order if s not in self.folded and self.stacks[s]]
        while True:
            if self.street == 3:
                return self._finish()
            self.street += 1
            if len(able) > 1:
                break
        self.bet = dict.fromkeys(self.order, 0)
        self.current, self.last_raise, self.acted = 0, BIG_BLIND, {}
        # Heads up and multi-way alike, the first live seat after the button opens.
        self.to_act = self._next_after(self.order[0] if len(self.order) == 2 else self.order[-1])

    def _finish(self):
        self.done, self.to_act = True, None
        live = [s for s in self.order if s not in self.folded]
        if len(live) > 1:
            self.street = 3
            board = self.board
            value = {s: strength(self.holes[s] + board) for s in live}
            self.shown = {s: self.holes[s] for s in live}
        else:
            value = {live[0]: ()}
        # Chips put in up to the same level form one pot, and levels with the same players are one pot.
        pots, floor = [], 0
        for level in sorted(set(self.total.values())):
            chips = sum(min(t, level) - min(t, floor) for t in self.total.values())
            eligible = [s for s in live if self.total[s] >= level]
            floor = level
            if pots and (not eligible or eligible == pots[-1][1]):
                pots[-1][0] += chips
            elif chips:
                pots.append([chips, eligible])
        for chips, eligible in pots:
            best = max(value[s] for s in eligible)
            winners = [s for s in eligible if value[s] == best]
            share, odd = divmod(chips, len(winners))
            winners.sort(key=self._from_button)
            for seat in winners:
                self.stacks[seat] += share
            # As PokerKit does it: the chips that do not divide go to the first winner left of the button.
            self.stacks[winners[0]] += odd

    def _from_button(self, seat):
        left_of_button = self.order if len(self.order) > 2 else self.order[::-1]
        return left_of_button.index(seat)
