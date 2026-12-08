"""Who is the authority for each capability while two tools coexist, and where they collide."""

from __future__ import annotations

CAPS = [
    ("Device inventory and attributes", "incumbent", "fleet", "migrate", "fleet reads the same facts through osquery; keep the incumbent as the source for purchase and lease data only"),
    ("Disk encryption enforcement", "incumbent", "both", "conflict", "both tools set it today; this is the cohort that flaps. Choose one authority per OS before the wave"),
    ("OS patch and update policy", "incumbent", "none", "stay", "fleet reports patch level but does not push it in this plan; the incumbent stays the authority"),
    ("Software installation", "incumbent", "none", "stay", "app catalog stays where it is until a fleet self-service pilot proves out"),
    ("Compliance policies and queries", "none", "fleet", "migrate", "new in fleet: queries as code, reviewed in git"),
    ("Vulnerability and agent health data", "none", "fleet", "migrate", "freshness and enrollment health live here"),
    ("Certificate and Wi-Fi profiles", "incumbent", "none", "stay", "profiles tied to the identity provider stay with the incumbent"),
    ("Remote lock and wipe", "incumbent", "both", "conflict", "two tools able to wipe one device is a risk; keep wipe in one and disable it in the other"),
]


def matrix() -> dict:
    rows = [{"capability": c, "today": a, "target": b, "decision": d, "note": n} for c, a, b, d, n in CAPS]
    conflicts = [r for r in rows if r["decision"] == "conflict"]
    return {"rows": rows, "conflicts": len(conflicts), "must_resolve_before": "wave 2",
            "summary": f"{sum(r['decision'] == 'migrate' for r in rows)} capabilities migrate, "
                       f"{sum(r['decision'] == 'stay' for r in rows)} stay with the incumbent, {len(conflicts)} conflict and need one owner"}
