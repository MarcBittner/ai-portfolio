"""In-process stand-in with the SQS behaviours the design depends on: at-least-once
delivery, a receive count, and a dead-letter queue after max_receive."""
from __future__ import annotations

import threading
from collections import deque


class LocalQueue:
    def __init__(self, max_receive: int = 3, capacity: int = 200):
        self.max_receive = max_receive
        self.capacity = capacity
        self.ready: deque[dict] = deque()
        self.dead: deque[dict] = deque(maxlen=50)
        self._lock = threading.Lock()

    def send(self, body: dict) -> bool:
        with self._lock:
            if len(self.ready) >= self.capacity:
                return False
            self.ready.append({"body": body, "receives": 0})
            return True

    def receive(self) -> dict | None:
        with self._lock:
            if not self.ready:
                return None
            msg = self.ready.popleft()
            msg["receives"] += 1
            return msg

    def nack(self, msg: dict) -> bool:
        """Return True when the message moved to the dead-letter queue."""
        with self._lock:
            if msg["receives"] >= self.max_receive:
                self.dead.append(msg)
                return True
            self.ready.append(msg)
            return False
