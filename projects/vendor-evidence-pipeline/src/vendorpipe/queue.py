"""In-process stand-in for the SQS behaviour the pipeline relies on: at-least-once delivery,
receive counts, partial batch failure and a dead-letter queue."""
from dataclasses import dataclass


@dataclass
class Message:
    id: str
    body: dict
    receive_count: int = 0
    error: str = ""


class Queue:
    def __init__(self, max_receive: int = 3):
        self.max_receive = max_receive
        self.ready: list[Message] = []
        self.dead: list[Message] = []
        self._n = 0

    def send(self, body: dict) -> Message:
        self._n += 1
        m = Message(f"msg-{self._n:03d}", body)
        self.ready.append(m)
        return m

    def drain(self, handler, batch: int = 10) -> None:
        while self.ready:
            taken, self.ready = self.ready[:batch], self.ready[batch:]
            for m in taken:
                m.receive_count += 1
            records = [{"messageId": m.id, "body": m.body, "attributes": {"ApproximateReceiveCount": m.receive_count}}
                       for m in taken]
            failed = {f["itemIdentifier"]: f.get("error", "") for f in handler({"Records": records})["batchItemFailures"]}
            for m in taken:
                if m.id not in failed:
                    continue
                m.error = failed[m.id]
                (self.dead if m.receive_count >= self.max_receive else self.ready).append(m)

    def redrive(self) -> int:
        moved, self.dead = self.dead, []
        for m in moved:
            m.receive_count, m.error = 0, ""
        self.ready.extend(moved)
        return len(moved)
