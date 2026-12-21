"""Fictional hospital feeds that misbehave on purpose: rate limits, 503s, duplicates, bad messages."""
from __future__ import annotations

import random
from dataclasses import dataclass, field


class RateLimited(Exception):
    pass


class Unavailable(Exception):
    pass


@dataclass
class Hospital:
    name: str
    messages: list[str]
    page_size: int = 5
    rate_limit_every: int = 0
    fail_first: dict[int, int] = field(default_factory=dict)
    calls: int = 0
    _fails: dict[int, int] = field(default_factory=dict)

    async def fetch_page(self, page: int) -> tuple[list[str], bool]:
        self.calls += 1
        if self.rate_limit_every and self.calls % self.rate_limit_every == 0:
            raise RateLimited(self.name)
        left = self._fails.setdefault(page, self.fail_first.get(page, 0))
        if left > 0:
            self._fails[page] = left - 1
            raise Unavailable(f"{self.name} page {page}")
        lo = page * self.page_size
        return self.messages[lo : lo + self.page_size], lo + self.page_size < len(self.messages)


def _msg(kind: str, cid: str, mrn: str, name: str, day: int, obx: str = "") -> str:
    ev = "ADT^A01" if kind == "adt" else "ORU^R01"
    head = f"MSH|^~\\&|LAB|HOSP|ETL|REG|202611{day:02d}0830||{ev}|{cid}|P|2.5\r"
    pid = f"PID|1||{mrn}^^^HOSP||{name}||19600101|F\r"
    return head + pid + obx


def make_hospitals(seed: int = 7, scenario: str = "flaky") -> list[Hospital]:
    rng = random.Random(seed)
    out: list[Hospital] = []
    for h, hname in enumerate(["north-general", "river-medical", "st-anne"]):
        msgs: list[str] = []
        for i in range(12):
            mrn = f"{h}{rng.randint(1000, 9999)}"
            nm = rng.choice(["Okafor^Ada", "Lindqvist^Eero", "Reyes^Marta", "Kim^Joon"])
            day = rng.randint(1, 28)
            if i % 3 == 0:
                msgs.append(_msg("adt", f"{hname}-{i:03d}", mrn, nm, day))
            else:
                obx = f"OBX|1|NM|{rng.choice(['718-7', '4548-4', '2345-7'])}^lab||{rng.randint(4, 180)}|g/dL\r"
                msgs.append(_msg("oru", f"{hname}-{i:03d}", mrn, nm, day, obx))
        if scenario == "flaky":
            msgs.append(msgs[2])
            msgs.append("MSH|^~\\&|LAB|HOSP|ETL|REG|20261105||ZZZ^Z9|bad-1|P|2.5\rPID|1||\r")
            msgs.append(msgs[4].replace("202611", "bad"))
        out.append(
            Hospital(
                hname,
                msgs,
                rate_limit_every=3 if scenario == "flaky" and h == 0 else 0,
                fail_first={1: 2} if scenario == "flaky" and h == 1 else {},
            )
        )
    return out
