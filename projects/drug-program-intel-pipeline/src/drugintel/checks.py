"""Gates a run must pass before its records can change the published table."""

MAX_REJECTED = 0.4


def run_checks(results: list[dict], before: list[dict], after: list[dict]) -> list[dict]:
    rejected = sum(r["record"] is None for r in results)
    share = rejected / len(results) if results else 0
    after_by_name = {(n, p["indication"]): p for p in after for n in [p["name"], *p["aliases"]]}
    backwards = [p["name"] for p in before
                 if (now := after_by_name.get((p["name"], p["indication"]))) and now["phase"] < p["phase"]]
    lost = [p["name"] for p in before if (p["name"], p["indication"]) not in after_by_name]
    return [
        {"name": "Readable records", "ok": share <= MAX_REJECTED, "blocking": True,
         "detail": f"{rejected} of {len(results)} set aside (limit {MAX_REJECTED:.0%})"},
        {"name": "No program disappears", "ok": not lost, "blocking": True,
         "detail": ", ".join(lost) or f"all {len(before)} still present"},
        {"name": "No phase moves backwards", "ok": not backwards, "blocking": False,
         "detail": ", ".join(backwards) or "none did"},
    ]
