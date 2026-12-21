"""Two simulated third-party CRM APIs with the quirks real ones have: different paging and field shapes, a 429, a duplicate and a bad record."""
from __future__ import annotations

from dataclasses import dataclass

PAGE = 200
COMPANIES = 400
SF_RANGE = (0, 2400)
HS_RANGE = (1200, 3600)
RATE_LIMIT_PAGE = 3


class RateLimited(Exception):
    def __init__(self, retry_after: float):
        super().__init__(f"429 retry after {retry_after}s")
        self.retry_after = retry_after


def email(i: int) -> str:
    return f"user{i}@acct{i % COMPANIES}.example"


def modified(i: int) -> int:
    return 1_700_000_000 + (i * 7919) % 2_000_000


@dataclass
class Fault:
    rate_limited: set[int]


class Salesforce:
    name = "salesforce"

    def __init__(self, fault: Fault | None = None):
        self.fault = fault or Fault({RATE_LIMIT_PAGE})
        self.hit: set[int] = set()

    def query(self, cursor: int | None, since: int = 0) -> dict:
        ids = [i for i in range(*SF_RANGE) if modified(i) > since]
        start = cursor or 0
        page = start // PAGE
        if page in self.fault.rate_limited and page not in self.hit:
            self.hit.add(page)
            raise RateLimited(0.4)
        rows = ids[start : start + PAGE]
        records = [
            {"Id": f"003{i:06d}", "Email": email(i) if i % 997 else None, "Name": f"Contact {i}", "Account": {"Name": f"Acct {i % COMPANIES}"},
             "LastModifiedDate": modified(i)}
            for i in rows
        ]
        if records and start:
            records.append(dict(records[0]))
        nxt = start + PAGE
        return {"records": records, "done": nxt >= len(ids), "nextCursor": nxt}


class Hubspot:
    name = "hubspot"

    def search(self, after: str | None, since: int = 0) -> dict:
        ids = [i for i in range(*HS_RANGE) if modified(i) > since]
        start = int(after or 0)
        rows = ids[start : start + PAGE]
        results = [
            {"id": str(5_000_000 + i),
             "properties": {"email": email(i).upper(), "firstname": "Contact", "lastname": str(i), "company": f"Acct {i % COMPANIES}",
                            "hs_lastmodifieddate": modified(i)}}
            for i in rows
        ]
        nxt = start + PAGE
        return {"results": results, "paging": {"next": {"after": str(nxt)}} if nxt < len(ids) else None}
