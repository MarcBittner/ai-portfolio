from collections import deque


class Bus:
    """Topic log with synchronous, in-order delivery. Services talk only through it."""

    def __init__(self, keep: int = 200):
        self.log: deque = deque(maxlen=keep)
        self.seq = 0
        self._subs: dict[str, list] = {}

    def subscribe(self, topic, handler):
        self._subs.setdefault(topic, []).append(handler)

    def publish(self, topic, service, clock, data):
        self.seq += 1
        self.log.append({"seq": self.seq, "topic": topic, "service": service, "clock": clock, "data": data})
        for handler in self._subs.get(topic, []):
            handler(data)
