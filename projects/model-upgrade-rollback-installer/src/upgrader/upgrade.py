"""Preflight, shadow check, migration, resumable backfill, cutover, and rollback. Code makes every decision."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3

from . import store
from .model import GOLDEN, golden_expected, risk
from .sites import FAULTS, RELEASE, SITES

DESTRUCTIVE = re.compile(r"\b(DROP|RENAME|DELETE|TRUNCATE|UPDATE)\b", re.I)


def release_for(fault: str) -> tuple[dict, str, str]:
    """The release, the digest the vendor signed, and the digest of what arrived."""
    release = dict(RELEASE)
    if fault == "destructive":
        release["migration"] = [*RELEASE["migration"], "ALTER TABLE patients DROP COLUMN creatinine_unit"]
    signed = hashlib.sha256(json.dumps(release, sort_keys=True).encode()).hexdigest()
    arrived = hashlib.sha256(json.dumps(release, sort_keys=True).encode() + (b"!" if fault == "tampered" else b"")).hexdigest()
    return release, signed, arrived


def preflight(site_id: str, fault: str = "none") -> list[dict]:
    site, (release, signed, arrived) = SITES[site_id], release_for(fault)
    bad_sql = [s for s in release["migration"] if DESTRUCTIVE.search(s)]
    need = round(release["gb_per_thousand_rows"] * 1.0 + 2, 1)
    return [
        {"check": "Bundle is the one that was signed", "ok": signed == arrived,
         "detail": f"digest {arrived[:12]}" if signed == arrived else f"arrived {arrived[:12]}, signed {signed[:12]}"},
        {"check": "Upgrade path is supported", "ok": site["installed"].startswith(release["upgrades_from"]),
         "detail": f"installed {site['installed']}, release {release['version']} upgrades from 1.4.x" + ("" if site["installed"].startswith("1.4.") else ": install 1.4 first")},
        {"check": "Migration keeps the old version working", "ok": not bad_sql,
         "detail": f"{len(release['migration'])} statements, only adds" if not bad_sql else f"would break rollback: {bad_sql[0]}"},
        {"check": "Smallest batch fits on a worker", "ok": site["worker_gb"] >= need, "detail": f"needs {need} GB, workers have {site['worker_gb']} GB"},
    ]


def shadow(db: sqlite3.Connection, site: dict, release: dict, fault: str, unit_map: bool) -> list[dict]:
    """Run the new version beside the old one on this customer's own patients, before any traffic moves."""
    new, old = release["version"], site["installed"]
    if fault == "not_ready":
        return [{"check": "New version becomes ready", "ok": False, "detail": "readiness probe failed 12 of 12 times"}]
    checks = [{"check": "New version becomes ready", "ok": True, "detail": "readiness probe passed"}]
    got = [round(risk(new, a, c, "mg/dL", p, h)[0], 6) for a, c, p, h in GOLDEN]
    checks.append({"check": "Release test cohort matches", "ok": got == golden_expected(new), "detail": f"{len(GOLDEN)} of {len(GOLDEN)} shipped patients score as expected"})
    sample = db.execute(
        "SELECT p.age, p.creatinine, p.creatinine_unit, p.prior_admits, p.hba1c, s.risk FROM patients p JOIN scores s ON s.patient_id = p.id AND s.version = ?"
        " WHERE p.id % 5 = 0", (old,)).fetchall()
    new_risks = [risk(new, *r[:5], unit_map=unit_map)[0] for r in sample]
    shift = sum(n - r[5] for n, r in zip(new_risks, sample, strict=True)) / len(sample)
    high_old = 100 * sum(r[5] > 0.5 for r in sample) / len(sample)
    high_new = 100 * sum(n > 0.5 for n in new_risks) / len(sample)
    checks.append({"check": "Average risk on their patients barely moves", "ok": abs(shift) <= release["max_mean_shift"],
                   "detail": f"shift {shift:+.3f} on {len(sample):,} patients, limit {release['max_mean_shift']}"})
    checks.append({"check": "Number flagged high risk barely moves", "ok": abs(high_new - high_old) <= release["max_high_risk_change"],
                   "detail": f"{high_old:.1f}% before, {high_new:.1f}% after, limit {release['max_high_risk_change']:.0f} points"})
    p95 = 910 if fault == "slow" else 230
    checks.append({"check": "Fast enough on their hardware (simulated)", "ok": p95 <= release["latency_budget_ms"], "detail": f"p95 {p95} ms, budget {release['latency_budget_ms']} ms"})
    return checks


def backfill(db: sqlite3.Connection, site: dict, release: dict, unit_map: bool, log) -> None:
    new, chunk, last, batches = release["version"], site["chunk"], 0, 0
    while True:
        rows = db.execute("SELECT id, age, creatinine, creatinine_unit, prior_admits, hba1c FROM patients WHERE id > ? ORDER BY id LIMIT ?", (last, chunk)).fetchall()
        if not rows:
            break
        need = release["gb_per_thousand_rows"] * len(rows) / 1000 + 2
        if need > site["worker_gb"]:
            log("Backfill", "warn", f"worker out of memory on a batch of {len(rows):,} ({need:.1f} GB needed, {site['worker_gb']} GB there). "
                f"Halving the batch and resuming after patient {last:,}; nothing is scored twice.")
            chunk //= 2
            continue
        db.execute("BEGIN")
        scored = ((r[0], new, risk(new, *r[1:], unit_map=unit_map)) for r in rows)
        db.executemany("INSERT INTO scores (patient_id, version, risk, top_factor) VALUES (?,?,?,?)", ((i, v, round(s, 6), why) for i, v, (s, why) in scored))
        last, batches = rows[-1][0], batches + 1
        db.execute("INSERT OR REPLACE INTO backfill_checkpoint VALUES (?,?)", (new, last))
        db.execute("COMMIT")
    log("Backfill", "ok", f"{last:,} patients scored by {new} in {batches} batches, checkpoint saved after each")


def run(site_id: str, fault: str = "none", unit_map: bool = False, approver: str = "") -> dict:
    if site_id not in SITES or fault not in FAULTS:
        raise KeyError(site_id if site_id not in SITES else fault)
    if not approver.strip():
        raise PermissionError("a named operator on the customer side must approve")
    site, (release, _, _) = SITES[site_id], release_for(fault)
    steps: list[dict] = []

    def log(step: str, state: str, detail: str) -> None:
        steps.append({"step": step, "state": state, "detail": detail})

    db = store.create(site)
    before = store.fingerprint(db)
    out = {"site": site["name"], "from": site["installed"], "to": release["version"], "approver": approver.strip(), "steps": steps,
           "preflight": preflight(site_id, fault), "health": [], "fingerprint_before": before}

    def finish(outcome: str, reason: str) -> dict:
        after = store.fingerprint(db)
        out.update(outcome=outcome, reason=reason, fingerprint_after=after, restored=after == before,
                   active_version=store.active_version(db), old_version_rows=store.old_version_query(db, site["installed"]), patients=site["patients"])
        db.close()
        return out

    failed = [c for c in out["preflight"] if not c["ok"]]
    if failed:
        log("Preflight", "bad", f"{failed[0]['check']}: {failed[0]['detail']}. Nothing was touched.")
        return finish("blocked", failed[0]["check"])
    log("Preflight", "ok", f"{len(out['preflight'])} checks passed, approved by {out['approver']}")
    for sql in release["migration"]:
        db.execute(sql)
    log("Migrate", "ok", f"schema expanded; {site['installed']} still reads all {store.old_version_query(db, site['installed']):,} of its rows")

    def rollback(reason: str) -> dict:
        db.execute("DELETE FROM scores WHERE version = ?", (release["version"],))
        for sql in release["rollback"]:
            db.execute(sql)
        db.execute("UPDATE deployment SET value = ? WHERE key = 'active_version'", (site["installed"],))
        same = store.fingerprint(db) == before
        log("Roll back", "ok" if same else "bad", f"traffic stayed on {site['installed']}; schema and data " + ("match the pre-upgrade hash exactly" if same else "DO NOT match the pre-upgrade hash"))
        return finish("rolled back", reason)

    out["health"] = shadow(db, site, release, fault, unit_map)
    failed = [c for c in out["health"] if not c["ok"]]
    if failed:
        log("Shadow check", "bad", "; ".join(f"{c['check']}: {c['detail']}" for c in failed))
        return rollback(failed[0]["check"])
    log("Shadow check", "ok", f"{len(out['health'])} health checks passed on their own data")
    backfill(db, site, release, unit_map, log)
    scored = db.execute("SELECT COUNT(*) FROM scores WHERE version = ?", (release["version"],)).fetchone()[0]
    if scored != site["patients"]:
        return rollback("Every patient has a new score")
    db.execute("UPDATE deployment SET value = ? WHERE key = 'active_version'", (release["version"],))
    log("Switch traffic", "ok", f"{release['version']} is live; {site['installed']} scores kept for a one-step revert")
    return finish("upgraded", "")
