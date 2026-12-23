"""In-process stand-in with the same methods as the Google Cloud backend, for tests and a quick local run."""

from collections import deque


class MemoryBackend:
    name = "in-process stand-in"

    def __init__(self):
        self.reset({})
        self.queue: deque = deque()

    def reset(self, stock):
        self.stock = dict(stock)
        self.orders: dict = {}
        self.queue = deque()
        self.dead: list = []
        self._next = 0

    def publish(self, orders):
        for o in orders:
            self._next += 1
            self.queue.append((o, str(self._next)))

    def consume(self, handle):
        while self.queue:
            order, message_id = self.queue.popleft()
            if not handle(order, message_id):
                self.queue.append((order, message_id))

    def reserve(self, key, order):
        from .shop import decide

        result = decide(order, key in self.orders, self.stock[order.size])
        if result == "reserved":
            self.stock[order.size] -= order.qty
        if result != "repeat":
            self.orders[key] = (order, result)
        return result

    def dead_letter(self, order):
        self.dead.append(order)

    def take_dead_letters(self):
        dead, self.dead = self.dead, []
        return dead

    def dead_letter_count(self):
        return len(self.dead)

    def available(self):
        return dict(self.stock)

    def reserved_lines(self):
        return [(o.order_id, o.size, o.qty) for o, result in self.orders.values() if result == "reserved"]
