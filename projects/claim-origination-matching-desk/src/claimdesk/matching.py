"""Consent-gated matching: a source is read only if the person granted it."""

from __future__ import annotations

from dataclasses import dataclass, field

from .data import AS_OF, CLAIMS, PEOPLE, SOURCE_LABELS

HOPPER_STATES = {"CA", "NY", "TX", "FL"}


class ConsentError(Exception):
    pass


@dataclass
class Vault:
    person: str
    granted: set[str]
    log: list[dict] = field(default_factory=list)
    _seen: set[str] = field(default_factory=set)

    def read(self, source: str) -> list[dict]:
        if source not in self.granted:
            raise ConsentError(source)
        rows = PEOPLE[self.person]["sources"][source]
        if source not in self._seen:
            self._seen.add(source)
            self.log.append({"source": source, "records": len(rows)})
        return rows


def _between(d: str, a: str, b: str) -> bool:
    return a <= d <= b


def _evaluate(claim_id: str, rows: list[dict]) -> tuple[list[str], int | None]:
    if claim_id == "CL-1":
        hit = [r for r in rows if r["vendor"] == "Northwind Fitness"
               and _between(r["date"], "2023-01-01", "2026-06-14")]
        return [r["id"] for r in hit[:1]], 6000 if hit else None
    if claim_id == "CL-2":
        hit = [r for r in rows if r["service"] == "Hopper Rides" and r["state"] in HOPPER_STATES]
        return [r["id"] for r in hit[:1]], 4500 if hit else None
    if claim_id == "CL-3":
        hit = [r for r in rows if r["carrier"] == "SkyLine Air"
               and _between(r["date"], "2019-01-01", "2022-12-31")]
        total = sum(r["cents"] for r in hit)
        return [r["id"] for r in hit], min(9000, total * 15 // 1000) if hit else None
    if claim_id == "CL-4":
        hit = [r for r in rows if r["vendor"] == "CareLink Telehealth"
               and _between(r["date"], "2021-01-01", "2026-05-30")]
        return [r["id"] for r in hit[:1]], 12000 if hit else None
    hit = [r for r in rows if r["vendor"] == "StreamBox"
           and _between(r["date"], "2020-01-01", "2025-12-31")]
    return [r["id"] for r in hit[:1]], 3500 if hit else None


def match(person: str, granted: list[str]) -> dict:
    vault = Vault(person, set(granted))
    results = []
    for claim in CLAIMS:
        base = {"claim": claim["id"], "name": claim["name"], "rule": claim["rule"],
                "deadline": claim["deadline"], "source": claim["source"],
                "source_label": SOURCE_LABELS[claim["source"]]}
        if claim["source"] not in vault.granted:
            results.append({**base, "status": "locked", "evidence": [], "payout_cents": None})
            continue
        evidence, payout = _evaluate(claim["id"], vault.read(claim["source"]))
        if payout is None:
            status = "not_eligible"
        elif claim["deadline"] < AS_OF:
            status = "expired"
        else:
            status = "eligible"
        results.append({**base, "status": status, "evidence": evidence,
                        "payout_cents": payout if status != "not_eligible" else None})
    total = sum(r["payout_cents"] or 0 for r in results if r["status"] == "eligible")
    return {"person": person, "name": PEOPLE[person]["name"], "granted": sorted(vault.granted),
            "results": results, "total_cents": total, "access_log": vault.log}
