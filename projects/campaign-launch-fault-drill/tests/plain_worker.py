"""An ordinary worker with ordinary services, written without the search in src/drill/play.py.

The tests let it run with random faults. If it breaks a promise the search did not list, or never
breaks one the search did list, one of the two is wrong.
"""
import random


class Lost(Exception):
    pass


class Refused(Exception):
    pass


class Crashed(Exception):
    pass


class Service:
    def __init__(self, step):
        self.step, self.rows, self.keys, self.tombs, self.balance, self.next_id = step, {}, {}, False, 0, 0

    def create(self, value):
        if self.step.idempotency_key and (self.tombs or "run" in self.keys):
            return self.keys.get("run")
        self.next_id += 1
        self.rows[self.next_id] = value
        self.balance += 1
        if self.step.idempotency_key:
            self.keys["run"] = self.next_id
        return self.next_id

    def cancel(self, row_id):
        if self.step.cancel_by == "key":
            self.rows.clear()
            self.tombs = self.tombs or self.step.early_cancel == "remembered"
        elif self.step.cancel_by == "id":
            self.rows.pop(row_id, None)
        else:
            self.balance -= 1
            if self.rows:
                self.rows.popitem()


class Run:
    def __init__(self, spec, faults, rng: random.Random):
        self.spec, self.left, self.rng = spec, faults, rng
        self.services = {s.id: Service(s) for s in spec.steps if not s.decision}
        self.disk, self.memory, self.asked = {}, {}, {}
        self.on_the_way, self.broken, self.seen = [], set(), False

    def fault(self, *kinds):
        if self.left and self.rng.random() < 0.35:
            self.left -= 1
            return self.rng.choice(kinds)
        return ""

    def look(self):
        for s in self.spec.steps:
            if s.decision:
                continue
            here = self.services[s.id]
            self.seen |= s.public and bool(here.rows)
            if s.cancel_by == "amount" and here.balance < 0:
                self.broken.add(("over", s.id))
            if here.rows and any(not self.services[n].rows for n in s.needs):
                self.broken.add(("bare", s.id))

    def post(self, all_of_them=False):
        while self.on_the_way and (all_of_them or self.rng.random() < 0.3):
            step, value = self.on_the_way.pop(self.rng.randrange(len(self.on_the_way)))
            self.services[step].create(value)
            self.look()

    def ask_model(self, step):
        n = self.asked[step.id] = self.asked.get(step.id, 0) + 1
        return step.decision[min(n, len(step.decision)) - 1]

    def call(self, step, may_refuse):
        self.post()
        if step.decision:
            kind = self.fault("reply", "refuse")
            if kind == "refuse":
                raise Refused
            answer = self.ask_model(step)
            if kind:
                raise Lost
            (self.disk if step.save_answer else self.memory)[step.id] = answer
            return
        value = None
        if step.uses:
            asked = next(s for s in self.spec.steps if s.id == step.uses)
            if step.uses not in self.disk and step.uses not in self.memory:
                self.memory[step.uses] = self.ask_model(asked)
            value = self.disk.get(step.uses) or self.memory[step.uses]
        kind = self.fault("reply", "call", "slow", "crash", *(["refuse"] if may_refuse else []))
        if kind == "refuse":
            raise Refused
        if kind == "call":
            raise Lost
        if kind == "slow":
            self.on_the_way.append((step.id, value))
            raise Lost
        row = self.services[step.id].create(value)
        self.look()
        if kind == "reply":
            raise Lost
        if kind == "crash":
            raise Crashed
        self.disk[f"id:{step.id}"] = row

    def forward(self):
        live = False
        for n, step in enumerate(self.spec.steps):
            tries, open_call = 0, False
            while True:
                bound = self.spec.after_live == "finish" and (live or (step.public and open_call))
                try:
                    self.call(step, may_refuse=not bound)
                    break
                except Crashed:
                    self.memory, open_call = {}, True
                    continue
                except Refused:
                    pass
                except Lost:
                    tries, open_call = tries + 1, True
                    if tries < self.spec.tries or (self.spec.after_live == "finish" and (live or step.public)):
                        continue
                return n if open_call and self.spec.unanswered_step == "cancel" else n - 1
            live = live or step.public
        return None

    def back(self, n):
        for step in reversed(self.spec.steps[:n + 1]):
            if step.decision or not step.cancel or (step.cancel_by == "id" and not self.disk.get(f"id:{step.id}")):
                continue
            while True:
                self.post()
                self.services[step.id].cancel(self.disk.get(f"id:{step.id}"))
                self.look()
                if not self.fault("reply") or step.cancel_by == "id":
                    break

    def play(self):
        n = self.forward()
        if n is not None:
            self.back(n)
        self.post(all_of_them=True)
        for s in self.spec.steps:
            if s.decision:
                values = {v for t in self.spec.steps if t.uses == s.id for v in self.services[t.id].rows.values()}
                if n is None and len(values) > 1:
                    self.broken.add(("mismatch", s.id))
            elif n is None and len(self.services[s.id].rows) > 1:
                self.broken.add(("twice", s.id))
            elif n is not None and self.services[s.id].rows:
                self.broken.add(("left", s.id))
        if n is not None and self.seen:
            self.broken.add(("seen", next(s.id for s in self.spec.steps if s.public)))
        return self.broken
