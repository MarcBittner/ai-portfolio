"""A synthetic multi-tenant sponsorship-reporting system and the probes that run against it.

Every probe executes code (queries, replays, restores, ingests, fits) and reports what happened;
nothing is read from a list of "known defects" except the switches that build the system.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re

TENANTS = ("brand-a", "brand-b", "brand-c")
ENDPOINTS = ("campaign_summary", "audience_breakdown", "sponsor_roi", "partner_feed_status", "export_csv", "share_link")
UNGUARDED = frozenset({"export_csv", "share_link"})
SENSITIVE = ("login", "role_change", "report_export", "report_delete", "share_link_create",
             "token_create", "token_rotate", "user_offboard", "backup_restore", "config_change")
UNLOGGED = frozenset({"report_export", "share_link_create", "role_change", "user_offboard"})
PARTNERS = ("ticketing", "broadcast", "social", "venue")
DEFECTS = ("shared_admin", "tenant_leak", "plaintext_tokens", "audit_gaps", "no_runbook",
           "unreviewed_deploys", "backup_untested", "feed_unvalidated", "leaky_backtest")
TODAY = "2026-12-01"


def world(seed: int) -> dict:
    rng = random.Random(seed)
    rows, owner = [], {}
    for t in TENANTS:
        for i in range(1, 4):
            c = f"{t[-1].upper()}-{i}"
            owner[c] = t
            base = rng.randint(8000, 30000)
            for d in range(30):
                imp = int(base * (0.8 + 0.4 * rng.random()))
                rows.append({"tenant": t, "campaign": c, "day": d, "impressions": imp,
                             "engagements": int(imp * (0.02 + 0.03 * rng.random()))})
    return {"rows": rows, "owner": owner}


def fetch(w: dict, endpoint: str, tenant: str, campaign: str, defects: frozenset[str]) -> list[dict]:
    rows = [r for r in w["rows"] if r["campaign"] == campaign]
    if endpoint in UNGUARDED and "tenant_leak" in defects:
        return rows
    return [r for r in rows if r["tenant"] == tenant]


def probe_tenant(w: dict, defects: frozenset[str]) -> dict | None:
    leaks: dict[str, int] = {}
    for ep in ENDPOINTS:
        n = sum(len(fetch(w, ep, t, c, defects)) for t in TENANTS for c, o in w["owner"].items() if o != t)
        if n:
            leaks[ep] = n
    if not leaks:
        return None
    return {"count": len(leaks), "share": len(leaks) / len(ENDPOINTS),
            "detail": f"{len(leaks)} of {len(ENDPOINTS)} report endpoints return another customer's rows when asked for it "
                      f"({', '.join(leaks)}); {sum(leaks.values())} foreign rows came back in the probe"}


def probe_audit(defects: frozenset[str]) -> dict | None:
    log: list[dict] = []

    def perform(action: str, user: str) -> None:
        if not ("audit_gaps" in defects and action in UNLOGGED):
            log.append({"actor": user, "action": action, "tenant": "brand-a", "ts": len(log)})

    for a in SENSITIVE:
        perform(a, "user-1")
    seen = {e["action"] for e in log if e["actor"] and e["tenant"]}
    missing = [a for a in SENSITIVE if a not in seen]
    if not missing:
        return None
    return {"count": len(missing), "share": len(missing) / len(SENSITIVE),
            "detail": f"{len(missing)} of {len(SENSITIVE)} security-relevant actions leave no audit entry ({', '.join(missing)})"}


def _checksum(rows: list) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def probe_backup(w: dict, seed: int, defects: frozenset[str]) -> dict | None:
    live = {"campaigns": sorted(w["owner"].items()), "exposures": w["rows"],
            "users": [f"user-{i}" for i in range(12 + seed % 5)],
            "integrations": [f"partner-{p}" for p in PARTNERS], "report_templates": list(ENDPOINTS)}
    snapshot = {k: json.loads(json.dumps(v)) for k, v in live.items() if not ("backup_untested" in defects and k == "integrations")}
    restored = {k: v for k, v in snapshot.items()}
    missing = [k for k in live if k not in restored]
    bad = [k for k in restored if _checksum(restored[k]) != _checksum(live[k])]
    last_test_days = None if "backup_untested" in defects else 21
    if not missing and not bad and last_test_days is not None:
        return None
    parts = []
    if missing:
        parts.append(f"a test restore is missing {len(missing)} of {len(live)} tables ({', '.join(missing)})")
    if last_test_days is None:
        parts.append("no restore has ever been tested")
    return {"count": len(missing) + len(bad) + (last_test_days is None), "share": max(len(missing) / len(live), 0.5 if last_test_days is None else 0),
            "detail": "; ".join(parts)}


def probe_feed(seed: int, defects: frozenset[str]) -> dict | None:
    known = {"A-1", "A-2", "B-1", "C-1"}
    good = {"partner": "ticketing", "campaign": "A-1", "day": "2026-11-20", "impressions": 1200, "engagements": 40}
    bad = [
        {**good, "impressions": -50},
        {**good, "day": "2027-03-01"},
        {**good, "campaign": "Z-9"},
        {**good, "impressions": "1,200"},
        {**good, "engagements": 5000},
        {**good, "partner": "unknown"},
        {**good, "impressions": 1.2},
        {k: v for k, v in good.items() if k != "campaign"},
    ]
    random.Random(seed).shuffle(bad)

    def lax(r: dict) -> bool:
        try:
            float(str(r["impressions"]).replace(",", ""))
            r["campaign"]
        except (KeyError, ValueError):
            return False
        return True

    def strict(r: dict) -> bool:
        try:
            imp, eng = r["impressions"], r["engagements"]
            ok = (isinstance(imp, int) and isinstance(eng, int) and imp >= 0 and 0 <= eng <= imp
                  and r["campaign"] in known and r["partner"] in PARTNERS and r["day"] <= TODAY)
        except KeyError:
            return False
        return ok

    ingest = lax if "feed_unvalidated" in defects else strict
    accepted = sum(ingest(dict(r)) for r in bad)
    if not accepted:
        return None
    return {"count": accepted, "share": accepted / len(bad),
            "detail": f"{accepted} of {len(bad)} deliberately malformed partner rows were accepted into the reporting tables "
                      "(negative counts, future dates, unknown campaign, text numbers, engagements above impressions)"}


def access_facts(seed: int, defects: frozenset[str]) -> dict:
    bad = "shared_admin" in defects
    accounts = [{"id": f"user-{i}", "mfa": not (bad and i < 5), "shared": bad and i == 0, "active": True, "employed": True}
                for i in range(14 + seed % 4)]
    if bad:
        accounts[-1]["employed"] = accounts[-2]["employed"] = False
    return {"sso": not bad, "accounts": accounts}


def probe_access(seed: int, defects: frozenset[str]) -> dict | None:
    f = access_facts(seed, defects)
    acc = f["accounts"]
    no_mfa = sum(not a["mfa"] for a in acc)
    shared = sum(a["shared"] for a in acc)
    stale = sum(a["active"] and not a["employed"] for a in acc)
    if f["sso"] and not (no_mfa or shared or stale):
        return None
    return {"count": no_mfa + shared + stale, "share": (no_mfa + shared + stale) / (len(acc) * 2),
            "detail": f"{no_mfa} of {len(acc)} accounts have no MFA, {shared} shared admin login in use, "
                      f"{stale} departed staff still active, single sign-on {'on' if f['sso'] else 'off'}"}


def probe_tokens(seed: int, defects: frozenset[str]) -> dict | None:
    rng = random.Random(seed)
    plain = "plaintext_tokens" in defects
    store = {p: ("tok_" + "".join(rng.choice("abcdef0123456789") for _ in range(16)) if plain else f"vault://partners/{p}")
             for p in PARTNERS}
    n = sum(bool(re.fullmatch(r"tok_[a-f0-9]{16}", v)) for v in store.values())
    if not n:
        return None
    return {"count": n, "share": n / len(PARTNERS),
            "detail": f"{n} of {len(PARTNERS)} partner API credentials are stored in the database in readable form"}


def probe_runbook(defects: frozenset[str]) -> dict | None:
    bad = "no_runbook" in defects
    runbook, rotation, drill = (not bad), (1 if bad else 3), (None if bad else 60)
    if runbook and rotation >= 2 and drill is not None and drill <= 180:
        return None
    return {"count": (not runbook) + (rotation < 2) + (drill is None), "share": 0.8,
            "detail": f"incident runbook {'present' if runbook else 'absent'}, on-call rota of {rotation}, "
                      f"{'no incident drill ever run' if drill is None else f'last drill {drill} days ago'}"}


def probe_changes(defects: frozenset[str]) -> dict | None:
    bad = "unreviewed_deploys" in defects
    reviews, direct, scan, secrets = (0 if bad else 1), (14 if bad else 0), (not bad), (3 if bad else 0)
    if reviews and not direct and scan and not secrets:
        return None
    return {"count": direct + secrets + (not reviews), "share": 0.7,
            "detail": f"{direct} direct pushes to the production branch in 30 days, required reviewers {reviews}, "
                      f"{secrets} credentials found in git history, secret scanning {'on' if scan else 'off'}"}


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def _fit(x: list[list[float]], y: list[float], lam: float = 1e-8) -> list[float]:
    k = len(x[0])
    a = [[math.fsum(r[i] * r[j] for r in x) + (lam if i == j else 0.0) for j in range(k)] for i in range(k)]
    return _solve(a, [math.fsum(r[i] * t for r, t in zip(x, y, strict=True)) for i in range(k)])


def _r2(y: list[float], p: list[float]) -> float:
    mu = math.fsum(y) / len(y)
    tot = math.fsum((v - mu) ** 2 for v in y)
    return 1 - math.fsum((v - q) ** 2 for v, q in zip(y, p, strict=True)) / tot


def _design(exp: list[float], degree: int) -> list[list[float]]:
    n = len(exp)
    return [[1.0, exp[t] / 100] + [(2 * t / (n - 1) - 1) ** k for k in range(1, degree + 1)] for t in range(n)]


def probe_forecast(seed: int, defects: frozenset[str]) -> dict | None:
    rng = random.Random(seed)
    n, hold = 52, 12
    exp = [60 + 30 * rng.random() for _ in range(n)]
    walk, y = 0.0, []
    for t in range(n):
        walk += rng.gauss(0.4, 2.0)
        y.append(walk + 0.2 * exp[t])
    leaky = "leaky_backtest" in defects
    x = _design(exp, 6 if leaky else 1)

    def score(train: list[int], test: list[int]) -> float:
        beta = _fit([x[i] for i in train], [y[i] for i in train])
        return _r2([y[i] for i in test], [sum(b * v for b, v in zip(beta, x[i], strict=True)) for i in test])

    honest = score(list(range(n - hold)), list(range(n - hold, n)))
    idx = list(range(n))
    rng.shuffle(idx)
    reported = score(idx[hold:], idx[:hold]) if leaky else honest
    gap = reported - honest
    if gap <= 0.15:
        return None
    clamp = lambda v: max(round(v, 2), -9.99)  # noqa: E731
    return {"count": 1, "share": min(1.0, gap / 3), "reported": clamp(reported), "honest": clamp(honest),
            "detail": f"the published backtest R-squared is {clamp(reported)} (random split of weeks), but holding out the last "
                      f"{hold} weeks in time gives {clamp(honest)}; neighbouring weeks leak across a random split"}


def run(defects: frozenset[str], seed: int) -> dict[str, dict]:
    w = world(seed)
    found = {
        "shared_admin": probe_access(seed, defects), "tenant_leak": probe_tenant(w, defects),
        "plaintext_tokens": probe_tokens(seed, defects), "audit_gaps": probe_audit(defects),
        "no_runbook": probe_runbook(defects), "unreviewed_deploys": probe_changes(defects),
        "backup_untested": probe_backup(w, seed, defects), "feed_unvalidated": probe_feed(seed, defects),
        "leaky_backtest": probe_forecast(seed, defects),
    }
    return {k: v for k, v in found.items() if v}
