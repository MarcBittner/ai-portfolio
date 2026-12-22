"""At-least-once queue with SQS semantics: visibility timeout, receive count, dead-letter queue."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol


@dataclass
class Message:
    receipt: str
    body: dict
    receives: int


class Queue(Protocol):
    def send(self, body: dict) -> None: ...
    def receive(self) -> Message | None: ...
    def delete(self, receipt: str) -> None: ...
    def retry(self, receipt: str, delay: int) -> None: ...
    def dead_letters(self) -> list[dict]: ...
    def redrive(self) -> int: ...


class LocalQueue:
    """In-process queue on a logical clock, so retries and backoff run without waiting."""

    def __init__(self, max_receives: int = 3, visibility: int = 30):
        self.max_receives, self.visibility = max_receives, visibility
        self.clock = 0
        self._next = 0
        self._live: dict[str, list] = {}  # receipt -> [visible_at, receives, body]
        self._dead: list[dict] = []

    def send(self, body: dict) -> None:
        self._next += 1
        self._live[str(self._next)] = [self.clock, 0, json.dumps(body)]

    def receive(self) -> Message | None:
        for receipt, item in list(self._live.items()):
            if item[0] > self.clock:
                continue
            if item[1] >= self.max_receives:
                self._dead.append(json.loads(item[2]))
                del self._live[receipt]
                continue
            item[0] = self.clock + self.visibility
            item[1] += 1
            return Message(receipt, json.loads(item[2]), item[1])
        return None

    def delete(self, receipt: str) -> None:
        self._live.pop(receipt, None)

    def retry(self, receipt: str, delay: int) -> None:
        if receipt in self._live:
            self._live[receipt][0] = self.clock + delay

    def advance(self) -> bool:
        if not self._live:
            return False
        self.clock = max(self.clock, min(i[0] for i in self._live.values()))
        return True

    def depth(self) -> int:
        return len(self._live)

    def dead_letters(self) -> list[dict]:
        return list(self._dead)

    def redrive(self) -> int:
        moved, self._dead = self._dead, []
        for body in moved:
            self.send(body)
        return len(moved)


class SqsQueue:
    """The same contract on Amazon SQS. The queue's redrive policy moves poison messages to the DLQ."""

    def __init__(self, client, url: str, dlq_url: str):
        self.sqs, self.url, self.dlq_url = client, url, dlq_url

    def send(self, body: dict) -> None:
        self.sqs.send_message(QueueUrl=self.url, MessageBody=json.dumps(body))

    def receive(self) -> Message | None:
        out = self.sqs.receive_message(QueueUrl=self.url, MaxNumberOfMessages=1, MessageSystemAttributeNames=["ApproximateReceiveCount"])
        for m in out.get("Messages", []):
            return Message(m["ReceiptHandle"], json.loads(m["Body"]), int(m["Attributes"]["ApproximateReceiveCount"]))
        return None

    def delete(self, receipt: str) -> None:
        self.sqs.delete_message(QueueUrl=self.url, ReceiptHandle=receipt)

    def retry(self, receipt: str, delay: int) -> None:
        self.sqs.change_message_visibility(QueueUrl=self.url, ReceiptHandle=receipt, VisibilityTimeout=delay)

    def _drain_dlq(self) -> list[dict]:
        found = []
        while out := self.sqs.receive_message(QueueUrl=self.dlq_url, MaxNumberOfMessages=10).get("Messages"):
            found += out
        return found

    def dead_letters(self) -> list[dict]:
        found = self._drain_dlq()
        for m in found:
            self.sqs.change_message_visibility(QueueUrl=self.dlq_url, ReceiptHandle=m["ReceiptHandle"], VisibilityTimeout=0)
        return [json.loads(m["Body"]) for m in found]

    def redrive(self) -> int:
        found = self._drain_dlq()
        for m in found:
            self.send(json.loads(m["Body"]))
            self.sqs.delete_message(QueueUrl=self.dlq_url, ReceiptHandle=m["ReceiptHandle"])
        return len(found)
