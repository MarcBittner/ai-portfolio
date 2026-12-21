"""Deterministic stand-ins for three SaaS APIs. Time is virtual: a wait advances the clock instead of sleeping,
so a five-minute outage replays in milliseconds and every run is repeatable."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

PAGE = 25


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def wait(self, seconds: float) -> None:
        self.now += max(0.0, seconds)


@dataclass
class Response:
    status: int
    body: dict = field(default_factory=dict)
    retry_after: float | None = None


def _drive(rng: random.Random, n: int) -> list[dict]:
    names = ["payroll-2026", "board-minutes", "customer-export", "roadmap", "incident-review", "pen-test-report",
             "hiring-plan", "api-keys-notes", "vendor-contracts", "q3-forecast"]
    out = []
    for i in range(n):
        sharing = rng.choices(["private", "domain", "link", "public"], [55, 25, 14, 6])[0]
        out.append({"id": f"f{i:03d}", "name": f"{rng.choice(names)}-{i}", "owner": f"user{rng.randrange(40)}",
                    "sharing": sharing, "external_viewers": rng.choice([0, 0, 0, 2, 5, 11]) if sharing != "private" else 0,
                    "label": rng.choices(["none", "internal", "confidential"], [60, 25, 15])[0], "version": 1})
    return out


def _directory(rng: random.Random, n: int) -> list[dict]:
    out = []
    for i in range(n):
        role = rng.choices(["member", "admin", "guest"], [70, 10, 20])[0]
        out.append({"id": f"u{i:03d}", "email": f"user{i}@example.test", "role": role,
                    "mfa": rng.random() > (0.35 if role == "admin" else 0.2), "last_login_days": rng.choice([1, 3, 9, 30, 95, 140, 220]),
                    "version": 1})
    return out


def _apps(rng: random.Random, n: int) -> list[dict]:
    names = ["Mailmerge Pro", "CalSync", "Notes AI", "Deal Tracker", "Export Bot", "Meeting Notes", "Backup Hero"]
    scopes = [["read.profile"], ["read.files"], ["read.files", "write.files"], ["read.mail", "write.mail", "admin.all"],
              ["read.calendar"], ["read.mail.all"]]
    out = []
    for i in range(n):
        out.append({"id": f"a{i:03d}", "app": f"{rng.choice(names)} {i}", "scopes": rng.choice(scopes),
                    "users": rng.choice([3, 8, 24, 61, 140]), "verified": rng.random() > 0.3, "version": 1})
    return out


CONNECTORS = {
    "drive": {"name": "Fabrikam Drive", "kind": "file sharing", "seed": 11, "count": 120, "gen": _drive,
              "limit": 3, "window": 10.0, "what": "files and their sharing settings"},
    "directory": {"name": "Contoso Directory", "kind": "identity", "seed": 23, "count": 100, "gen": _directory,
                  "limit": 4, "window": 10.0, "what": "users, roles and sign-in security"},
    "apps": {"name": "Northwind Apps", "kind": "third-party app grants", "seed": 37, "count": 90, "gen": _apps,
             "limit": 2, "window": 10.0, "what": "OAuth app grants and their scopes"},
}

SCENARIOS = {
    "clean": {"title": "Healthy day", "blurb": "No faults; the rate limit is respected from the start."},
    "rate-limited": {"title": "Rate-limit storm", "blurb": "The provider allows only a few calls per window and answers 429 with Retry-After."},
    "flaky": {"title": "Flaky provider", "blurb": "Intermittent 503s and a slow page, on top of the rate limit."},
    "token-expiry": {"title": "Token expires mid-run", "blurb": "The access token is revoked after page 3; the run must refresh it once and continue."},
    "crash": {"title": "Worker crash between apply and checkpoint", "blurb": "The worker dies after writing page 3 but before saving the cursor; the next run replays that page."},
    "drift": {"title": "Provider changes a field", "blurb": "Page 3 starts returning a renamed field; a retry cannot fix it."},
}


class Provider:
    """One simulated API. `calls` counts every request, including the rejected ones."""

    def __init__(self, key: str, scenario: str, clock: Clock) -> None:
        c = CONNECTORS[key]
        self.key, self.scenario, self.clock = key, scenario, clock
        self.objects = c["gen"](random.Random(c["seed"]), c["count"])
        self.limit, self.window = c["limit"], c["window"]
        self.calls = 0
        self.rejected = 0
        self.stamps: list[float] = []
        self.token = "t1"
        self.revoked_once = False
        self.flaky_hits: set[int] = set()

    @property
    def pages(self) -> int:
        return -(-len(self.objects) // PAGE)

    def valid_token(self) -> str:
        return self.token

    def refresh_token(self) -> str:
        self.token = "t2"
        return self.token

    def list_page(self, cursor: int, token: str) -> Response:
        self.calls += 1
        n = self.calls
        if token != self.token:
            return Response(401, {"error": "token_expired"})
        if self.scenario == "token-expiry" and cursor >= 2 and not self.revoked_once:
            self.revoked_once = True
            self.token = "t-revoked"
            return Response(401, {"error": "token_expired"})
        if self.scenario in ("rate-limited", "flaky"):
            self.stamps = [s for s in self.stamps if s > self.clock.now - self.window]
            if len(self.stamps) >= self.limit:
                self.rejected += 1
                return Response(429, {"error": "rate_limited"}, retry_after=round(self.stamps[0] + self.window - self.clock.now, 1) or 1.0)
            self.stamps.append(self.clock.now)
        if self.scenario == "flaky" and n % 4 == 0 and n not in self.flaky_hits:
            self.flaky_hits.add(n)
            return Response(503, {"error": "unavailable"})
        start = cursor * PAGE
        rows = [dict(o) for o in self.objects[start:start + PAGE]]
        if self.scenario == "drift" and cursor >= 2:
            for r in rows:
                if "version" in r:
                    r["rev"] = r.pop("version")
        if self.scenario == "flaky" and cursor == 1:
            self.clock.wait(4.0)
        nxt = cursor + 1 if start + PAGE < len(self.objects) else None
        return Response(200, {"items": rows, "next": nxt})
