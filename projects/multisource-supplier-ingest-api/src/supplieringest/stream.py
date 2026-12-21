"""A partitioned append-only log with consumer groups, committed offsets and replay. One process, no broker: the semantics are what is shown."""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field


@dataclass
class Log:
    partitions: int = 4
    data: list[list[dict]] = field(default_factory=list)
    committed: dict[str, list[int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.data = [[] for _ in range(self.partitions)]

    def partition_for(self, key: str) -> int:
        return zlib.crc32(key.encode()) % self.partitions

    def append(self, rec: dict) -> tuple[int, int]:
        p = self.partition_for(rec["tenant"] + "/" + rec["supplier"])
        self.data[p].append(rec)
        return p, len(self.data[p]) - 1

    def group(self, name: str) -> list[int]:
        return self.committed.setdefault(name, [0] * self.partitions)

    def lag(self, name: str) -> list[int]:
        off = self.group(name)
        return [len(self.data[p]) - off[p] for p in range(self.partitions)]

    def consume(self, name: str, handler, batch: int = 50, crash_after: int | None = None) -> dict:
        """Process records in batches and commit after each batch. crash_after kills the consumer after that many records, mid-batch, before the commit."""
        off = self.group(name)
        handled = 0
        crashed = False
        for p in range(self.partitions):
            while off[p] < len(self.data[p]) and not crashed:
                end = min(off[p] + batch, len(self.data[p]))
                for i in range(off[p], end):
                    if crash_after is not None and handled >= crash_after:
                        crashed = True
                        break
                    handler(self.data[p][i])
                    handled += 1
                if crashed:
                    break
                off[p] = end
        return {"handled": handled, "crashed": crashed, "lag": self.lag(name), "committed": list(off)}
