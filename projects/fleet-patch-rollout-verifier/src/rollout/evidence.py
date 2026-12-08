"""Machine-readable evidence: KSI-style indicators with a re-verify date, and POA&M items for what is open."""

import datetime as dt

from rollout import analyse
from rollout.fleet import EVIDENCE_MAX_AGE_H, FIXED_VERSION, Fleet

AS_OF = dt.date(2026, 12, 8)
REVERIFY_DAYS = 3
SLA_DAYS = {"UNREACHABLE_ACCOUNT": 30, "RESTART_PENDING": 30, "FIPS_DRIFT": 30, "STALE_EVIDENCE": 15,
            "STALE_TEMPLATE": 30}
WEAKNESS = {"UNREACHABLE_ACCOUNT": "patch not delivered: package repository unreachable",
            "RESTART_PENDING": "patch installed but old library still loaded by the running service",
            "FIPS_DRIFT": "FIPS crypto mode off after patch",
            "STALE_EVIDENCE": "inventory evidence older than the freshness limit",
            "STALE_TEMPLATE": "golden image still bakes the vulnerable version"}


def indicators(fleet: Fleet) -> list[dict]:
    m = analyse.metrics(fleet)
    n = m["in_scope"]
    ver = {
        "KSI-PATCH": ("Patched version running on every in-scope host", m["verified"], n),
        "KSI-CRYPTO": ("FIPS crypto mode on every in-scope host", m["fips_ok"], n),
        "KSI-IMAGE": ("Golden image for every host group contains the fixed version",
                      m["templates"] - m["stale_templates"], m["templates"]),
        "KSI-EVIDENCE": (f"Inventory evidence newer than {EVIDENCE_MAX_AGE_H} hours", m["fresh"], n),
    }
    out = []
    for kid, (name, ok, total) in ver.items():
        out.append({"id": kid, "name": name, "measured": ok, "total": total,
                    "status": "pass" if ok == total else "fail",
                    "as_of": AS_OF.isoformat(),
                    "reverify_by": (AS_OF + dt.timedelta(days=REVERIFY_DAYS)).isoformat()})
    return out


def poam(fleet: Fleet) -> list[dict]:
    items = []
    for i, f in enumerate(analyse.findings(fleet), 1):
        items.append({"id": f"POAM-{i:04d}", "weakness": WEAKNESS[f["cause"]], "scope": f["value"],
                      "hosts": f["hosts"], "scheduled_completion":
                      (AS_OF + dt.timedelta(days=SLA_DAYS[f["cause"]])).isoformat(), "status": "open"})
    return items


def record(fleet: Fleet) -> dict:
    ind, items = indicators(fleet), poam(fleet)
    return {"format": "OSCAL-inspired assessment results (illustrative; not schema-validated)",
            "advisory": {"component": "openssl", "fixed_version": FIXED_VERSION},
            "as_of": AS_OF.isoformat(), "indicators": ind, "poam_items": items,
            "summary": {"passing": sum(i["status"] == "pass" for i in ind), "indicators": len(ind),
                        "open_poam": len(items)}}


def monthly_facts(fleet: Fleet) -> str:
    m, r = analyse.metrics(fleet), record(fleet)
    s = r["summary"]
    return (f"Month 2026-12. Advisory: openssl fixed in {FIXED_VERSION}. "
            f"{m['verified']} of {m['in_scope']} in-scope hosts ({m['verified_pct']}%) "
            f"verified running the fixed version; agents reported {m['reported_pct']}%. "
            f"{s['passing']} of {s['indicators']} indicators pass. {s['open_poam']} POA&M item(s) open. "
            f"Next re-verification by {r['indicators'][0]['reverify_by']}.")


def monthly_template(fleet: Fleet) -> str:
    r = record(fleet)
    lines = [monthly_facts(fleet)]
    for p in r["poam_items"]:
        lines.append(f"- {p['id']}: {p['weakness']} ({p['scope']}, {len(p['hosts'])} host(s)), "
                     f"due {p['scheduled_completion']}.")
    return "\n".join(lines)
