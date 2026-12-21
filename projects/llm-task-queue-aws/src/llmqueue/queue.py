from __future__ import annotations

import heapq
from dataclasses import dataclass, field


@dataclass
class Message:
    id: str
    body: dict
    visible_at: float = 0.0
    receives: int = 0
    state: str = "queued"
    seq: int = 0


@dataclass
class Queue:
    visibility_timeout: float = 30.0
    max_receives: int = 3
    msgs: dict[str, Message] = field(default_factory=dict)
    heap: list[tuple[float, int, str]] = field(default_factory=list)
    seq: int = 0

    def send(self, msg_id: str, body: dict, now: float) -> bool:
        if msg_id in self.msgs:
            return False
        self.seq += 1
        self.msgs[msg_id] = Message(msg_id, body, now, seq=self.seq)
        heapq.heappush(self.heap, (now, self.seq, msg_id))
        return True

    def _valid(self, entry: tuple[float, int, str]) -> bool:
        m = self.msgs[entry[2]]
        return m.state == "queued" and m.visible_at == entry[0] and m.seq == entry[1]

    def receive(self, now: float) -> Message | None:
        while self.heap:
            entry = self.heap[0]
            if not self._valid(entry):
                heapq.heappop(self.heap)
                continue
            if entry[0] > now:
                return None
            heapq.heappop(self.heap)
            m = self.msgs[entry[2]]
            m.receives += 1
            if m.receives > self.max_receives:
                m.state = "dead"
                continue
            m.visible_at = now + self.visibility_timeout
            self.seq += 1
            m.seq = self.seq
            heapq.heappush(self.heap, (m.visible_at, m.seq, m.id))
            return m
        return None

    def next_visible_at(self) -> float | None:
        while self.heap and not self._valid(self.heap[0]):
            heapq.heappop(self.heap)
        return self.heap[0][0] if self.heap else None

    def delete(self, msg_id: str) -> None:
        m = self.msgs.get(msg_id)
        if m and m.state == "queued":
            m.state = "done"

    def depth(self, now: float) -> dict[str, int]:
        queued = [m for m in self.msgs.values() if m.state == "queued"]
        return {
            "visible": sum(1 for m in queued if m.visible_at <= now),
            "in_flight": sum(1 for m in queued if m.visible_at > now),
            "dead_letter": sum(1 for m in self.msgs.values() if m.state == "dead"),
            "done": sum(1 for m in self.msgs.values() if m.state == "done"),
        }
