from __future__ import annotations

import random
from dataclasses import dataclass, field

PARTITIONS = 6
KINDS = ("sms_sent", "sms_delivered", "call_started", "call_ended", "email_sent")
DAY = 86400
BASE_TS = 1_767_225_600  # 2026-01-01 UTC
LATE_AFTER = 2 * DAY


@dataclass
class Stream:
    seed: int = 7
    partitions: list[list[dict]] = field(default_factory=lambda: [[] for _ in range(PARTITIONS)])
    produced: int = 0
    _rng: random.Random = field(init=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def produce(self, n: int, defects: bool) -> dict:
        r = self._rng
        injected = {"duplicate": 0, "bad_schema": 0, "late": 0}
        for _ in range(n):
            self.produced += 1
            acct = f"AC{r.randrange(40):03d}"
            ev = {
                "event_id": f"e{self.produced:07d}",
                "account": acct,
                "kind": r.choice(KINDS),
                "ts": BASE_TS + (self.produced // 40) * 3600 + r.randrange(3600),
                "units": r.randrange(1, 9),
            }
            roll = r.random() if defects else 1.0
            if roll < 0.03:
                ev["units"] = "many" if r.random() < 0.5 else -1
                injected["bad_schema"] += 1
            elif roll < 0.05:
                del ev["account"]
                injected["bad_schema"] += 1
            elif roll < 0.09:
                ev["ts"] -= LATE_AFTER + 3 * DAY
                injected["late"] += 1
            part = self.partitions[hash_acct(acct) % PARTITIONS]
            part.append(ev)
            if defects and roll >= 0.09 and r.random() < 0.04:
                part.append(dict(ev))
                injected["duplicate"] += 1
        return injected

    def end_offsets(self) -> list[int]:
        return [len(p) for p in self.partitions]


def hash_acct(acct: str) -> int:
    return sum(ord(c) * (i + 1) for i, c in enumerate(acct))
