"""Two fake CRM APIs with the quirks a real integration has to absorb."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

COMPANIES = [
    "Northwind Freight", "Acme Robotics", "Bluebird Dental", "Cobalt Analytics", "Delta Grain Co", "Evergreen Clinics",
    "Fathom Marine", "Granite Legal", "Harbor Foods", "Ironwood Labs", "Juniper Health", "Kestrel Aero",
    "Lumen Retail", "Meridian Bank", "Nimbus Cloudware", "Orchard Energy", "Pioneer Logistics", "Quarry Capital",
    "Redwood Schools", "Summit Outdoors", "Tidewater Shipping", "Umbra Security", "Vantage Insurance", "Willow Pharma",
]
STAGES_SF = ["Prospecting", "Qualification", "Proposal", "Negotiation", "Closed Won", "Closed Lost"]
STAGES_HS = ["appointmentscheduled", "qualifiedtobuy", "presentationscheduled", "decisionmakerboughtin", "closedwon", "closedlost"]
STAGE_MAP = dict(zip(STAGES_SF, STAGES_HS, strict=True))


def _domain(name: str) -> str:
    return name.lower().replace(" ", "").replace(".", "") + ".example"


@dataclass
class RateLimit:
    every: int = 0
    calls: int = 0

    def hit(self) -> bool:
        self.calls += 1
        return self.every > 0 and self.calls % self.every == 0


@dataclass
class Salesforce:
    """Offset-free `nextRecordsUrl` paging, ISO `SystemModstamp`, 429 with Retry-After."""

    seed: int = 7
    n: int = 600
    page: int = 200
    limit: RateLimit = field(default_factory=RateLimit)
    rows: list[dict] = field(init=False)

    def __post_init__(self) -> None:
        rnd = random.Random(self.seed)
        self.rows = []
        for i in range(self.n):
            name = COMPANIES[i % len(COMPANIES)]
            self.rows.append(
                {
                    "Id": f"006{i:012d}",
                    "Name": f"{name} - deal {i // len(COMPANIES) + 1}",
                    "AccountName": None if i % 41 == 0 else (name if i % 9 else name.upper()),
                    "StageName": rnd.choice(STAGES_SF),
                    "Amount": round(rnd.uniform(2_000, 180_000), 2) if i % 17 else None,
                    "CloseDate": f"2026-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}",
                    "SystemModstamp": 1_000 + i,
                }
            )

    def query(self, since: int, cursor: int = 0) -> dict:
        if self.limit.hit():
            return {"status": 429, "retry_after": 2}
        todo = [r for r in self.rows if r["SystemModstamp"] > since]
        chunk = todo[cursor : cursor + self.page]
        done = cursor + self.page >= len(todo)
        return {"status": 200, "records": chunk, "done": done, "next": None if done else cursor + self.page, "totalSize": len(todo)}

    def touch(self, count: int) -> None:
        top = max(r["SystemModstamp"] for r in self.rows)
        for k, r in enumerate(self.rows[:count]):
            r["SystemModstamp"] = top + 1 + k
            r["StageName"] = STAGES_SF[(STAGES_SF.index(r["StageName"]) + 1) % len(STAGES_SF)]


@dataclass
class HubSpot:
    """Opaque `after` cursor, properties nested under `properties`, amounts as strings, lower-case stage ids."""

    seed: int = 11
    n: int = 450
    page: int = 100
    limit: RateLimit = field(default_factory=RateLimit)
    rows: list[dict] = field(init=False)

    def __post_init__(self) -> None:
        rnd = random.Random(self.seed)
        self.rows = []
        for i in range(self.n):
            name = COMPANIES[(i * 5) % len(COMPANIES)]
            self.rows.append(
                {
                    "id": str(90_000 + i),
                    "properties": {
                        "dealname": f"{name} renewal {i}",
                        "company_domain": _domain(name),
                        "dealstage": "archived" if i % 37 == 5 else rnd.choice(STAGES_HS),
                        "amount": f"{rnd.uniform(1_000, 120_000):.2f}" if i % 13 else "",
                        "closedate": f"2026-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}T00:00:00Z",
                        "hs_lastmodifieddate": 5_000 + i,
                    },
                }
            )

    def search(self, since: int, after: str | None = None) -> dict:
        if self.limit.hit():
            return {"status": 429, "retry_after": 1}
        todo = [r for r in self.rows if r["properties"]["hs_lastmodifieddate"] > since]
        start = int(after.removeprefix("c_")) if after else 0
        chunk = todo[start : start + self.page]
        nxt = start + self.page
        return {"status": 200, "results": chunk, "paging": {"next": {"after": f"c_{nxt}"}} if nxt < len(todo) else None}

    def touch(self, count: int) -> None:
        top = max(r["properties"]["hs_lastmodifieddate"] for r in self.rows)
        for k, r in enumerate(self.rows[:count]):
            r["properties"]["hs_lastmodifieddate"] = top + 1 + k
            r["properties"]["dealstage"] = STAGES_HS[(STAGES_HS.index(r["properties"]["dealstage"]) + 1) % len(STAGES_HS)]
