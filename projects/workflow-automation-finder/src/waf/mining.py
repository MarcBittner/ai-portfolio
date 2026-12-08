"""Find what is worth automating from a recorded process log (weeks before go-live only)."""

from collections import Counter, defaultdict

from waf.data import CUSTOMERS, GO_LIVE_WEEK, process_log

MIN_DETERMINISM = 0.85


def candidates(cid: str) -> list[dict]:
    c = CUSTOMERS[cid]
    webhooks = set(c["environment"]["webhooks"])
    baseline = [r for r in process_log(cid) if r["week"] < GO_LIVE_WEEK]
    weeks = GO_LIVE_WEEK - 1
    by_step: dict[str, list[dict]] = defaultdict(list)
    for r in baseline:
        by_step[r["step"]].append(r)
    owners = {s["step"]: s["owner"] for s in c["steps"]}
    events = {s["step"]: s["event"] for s in c["steps"]}
    out = []
    for step, rows in by_step.items():
        mode, mode_n = Counter(r["outcome"] for r in rows).most_common(1)[0]
        determinism = mode_n / len(rows)
        hours_week = sum(r["minutes"] for r in rows) / 60 / weeks
        event = events[step]
        integrable = bool(event and event in webhooks)
        fit = integrable and determinism >= MIN_DETERMINISM
        out.append({
            "step": step, "owner": owners[step], "cases_per_week": round(len(rows) / weeks),
            "hours_per_week": round(hours_week, 1), "usual_outcome": mode,
            "determinism": round(determinism, 2), "trigger_event": event,
            "integrable": integrable, "automatable": fit,
            "score": round(hours_week * determinism * (1 if fit else 0), 2),
            "why": _why(integrable, determinism, event)})
    return sorted(out, key=lambda x: (-x["score"], -x["hours_per_week"]))


def _why(integrable: bool, determinism: float, event: str | None) -> str:
    if integrable and determinism >= MIN_DETERMINISM:
        return (f"{determinism:.0%} of cases end the same way and the input arrives as a "
                f"'{event}' webhook, so a handler can do it.")
    if not integrable:
        return "no webhook event carries this work; it starts from email, chat or a file."
    return f"only {determinism:.0%} of cases end the same way; it needs human judgement."


def naive_top(cid: str) -> str:
    return max(candidates(cid), key=lambda x: x["hours_per_week"])["step"]
