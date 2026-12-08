"""Deterministic synthetic telemetry for six incident classes. Failure signatures come from sim.simulate,
so metrics and the blast-radius model cannot disagree."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from . import failures, sim
from .topology import FLOWS

N = 60
KEYS = ["idp_outage", "key_rotation", "rate_limit_storm", "session_store_loss", "db_failover", "false_alarm"]
TITLES = {
    "idp_outage": "SSO logins failing for some tenants",
    "key_rotation": "Token verification errors after a key rotation",
    "rate_limit_storm": "429s across every tenant",
    "session_store_loss": "Logins and refreshes failing together",
    "db_failover": "Database errors and failed writes",
    "false_alarm": "Canary probe failing in one region",
}
GUIDED = ["key_rotation", "rate_limit_storm", "false_alarm"]
CUSTOMER_FLOWS = ["token_verify", "authz_check", "session_refresh", "sso_login", "password_login"]


@dataclass
class Telemetry:
    key: str
    onset: int
    series: dict[str, list[float]] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    logs: list[dict[str, Any]] = field(default_factory=list)
    alert: dict[str, Any] = field(default_factory=dict)

    def window(self, name: str, a: int, b: int) -> float:
        xs = self.series[name][a:b]
        return sum(xs) / len(xs)

    def clock(self, m: int) -> str:
        return f"10:{m:02d}" if m < 60 else f"11:{m - 60:02d}"


def _noise(rng: random.Random, base: float, rel: float) -> float:
    return max(0.0, base * (1 + rng.uniform(-rel, rel)))


def generate(key: str, seed: int = 0) -> Telemetry:
    rng = random.Random(f"{key}:{seed}")
    onset = 32 + rng.randint(-4, 4)
    t = Telemetry(key, onset)
    fail = failures.FAILURES.get(key)
    result = sim.simulate(fail) if fail else sim.simulate(None)
    dur = int(result["duration"]) if fail else 12
    end = min(N, onset + dur)
    live = range(onset, end)

    def base(name: str, v: float, rel: float = 0.15) -> list[float]:
        t.series[name] = [_noise(rng, v, rel) for _ in range(N)]
        return t.series[name]

    err = base("error_rate_pct", 0.05)
    for f in CUSTOMER_FLOWS:
        base(f"{f}_success_pct", 99.95, 0.0005)
    idp, kid, r429, top, sess, dbe, canary = (
        base("idp_upstream_errors", 2), base("jwks_unknown_kid", 1), base("ratelimit_429", 20),
        base("ratelimit_top_tenant_share", 0.2, 0.2), base("sessions_conn_errors", 0.3),
        base("db_primary_conn_errors", 0.3), base("canary_fail_us_west", 0.0, 0))
    base("db_replica_lag_s", 0.2)
    if fail:
        for m in live:
            err[m] = result["failed_pct"] * rng.uniform(0.9, 1.1)
            for f in CUSTOMER_FLOWS:
                t.series[f"{f}_success_pct"][m] = max(0.0, result["flows"][f] * rng.uniform(0.995, 1.005))
            canary[m] = 1.0
        spike = {
            "idp_outage": (idp, 420), "key_rotation": (kid, 900), "rate_limit_storm": (r429, 8000),
            "session_store_loss": (sess, 1200), "db_failover": (dbe, 800),
        }[key]
        for m in live:
            spike[0][m] = _noise(rng, spike[1], 0.2)
        if key == "rate_limit_storm":
            for m in live:
                top[m] = rng.uniform(0.9, 0.97)
        if key == "key_rotation":
            t.events.append({"at": onset - 1, "kind": "key_rotation", "what": "signing key rotated (kid 2026-12-a to 2026-12-b)"})
        if key == "db_failover":
            t.events.append({"at": onset, "kind": "db_failover", "what": "primary demoted, replica promoted"})
        t.alert = {"name": "AuthSuccessRateLow", "at": onset + 2, "region": "all"}
    else:
        for m in range(onset, end):
            canary[m] = 1.0
        t.alert = {"name": "SyntheticProbeFailing", "at": onset + 2, "region": "us-west"}
    t.events.append({"at": max(2, onset - 18 + rng.randint(-3, 3)), "kind": "deploy",
                     "what": "docs-site deploy (not in the auth path)"})
    msgs = {
        "idp_outage": "authn: upstream idp okta timeout after 5000ms",
        "key_rotation": "api: token verification failed: kid 2026-12-b not found in cached JWKS",
        "rate_limit_storm": "ratelimit: tenant t5 exceeded 5000 req/s, limiter saturated",
        "session_store_loss": "authn: sessions redis ECONNREFUSED",
        "db_failover": "authn: db primary connection refused (failover in progress)",
        "false_alarm": "canary: 401 from canary principal (credential expired)",
    }
    for m in list(live)[:: max(1, len(live) // 6)] if live else []:
        t.logs.append({"at": m, "level": "error", "msg": msgs[key]})
    if key == "false_alarm":
        for m in range(onset, min(N, onset + 6)):
            t.logs.append({"at": m, "level": "warn", "msg": msgs[key]})
    return t


def flow_labels() -> dict[str, str]:
    return {k: v["label"] for k, v in FLOWS.items()}
