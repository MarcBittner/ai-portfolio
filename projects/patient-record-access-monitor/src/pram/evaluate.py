"""Score the monitor and a naive after-hours rule against a hand-typed list of the planted incidents."""

from pram import monitor

PLANTED = {("n-okafor", "pt-901"), ("t-ito", "pt-902"), ("c-brooks", "pt-903"),
           ("b-novak", "bulk"), ("svc-reminders", "scope")}
BENIGN = {("n-reyes", "pt-904"), ("p-shah", "pt-905"), ("l-haddad", "pt-906")}


def _key(staff: str, patients: list[str], fix: str) -> tuple[str, str]:
    return (staff, "bulk" if fix == "bulk" else "scope" if fix == "scopes" else patients[0])


def evaluate() -> dict:
    found = {_key(a["staff"], a["patients"], a["fix"]) for a in monitor.alerts()}
    naive = [e for e in monitor.EVENTS if e.hour < 7 or e.hour >= 19]
    naive_hits = set()
    for e in naive:
        for staff, target in PLANTED:
            service = target in ("bulk", "scope")
            if e.staff == staff and ((service and monitor.signals(e, monitor.EVENTS)) or e.patient == target):
                naive_hits.add((staff, target))
    naive_noise = sum(not monitor.signals(e, monitor.EVENTS) for e in naive)
    full = monitor.replay(set(monitor.CONTROLS))
    return {
        "planted": len(PLANTED),
        "monitor": {"caught": len(found & PLANTED), "false_cases": len(found - PLANTED),
                    "benign_flagged": len(found & BENIGN)},
        "after_hours_rule": {"caught": len(naive_hits), "rows_to_review": len(naive), "innocent_rows": naive_noise},
        "controls": {"blocked": full["blocked"], "legit_blocked": full["legit_blocked"]},
        "passed": found == PLANTED and full["legit_blocked"] == 0,
    }


if __name__ == "__main__":
    r = evaluate()
    print(r)
    raise SystemExit(0 if r["passed"] else 1)
