"""Risk-based test selection and the release criteria."""

from .data import COMPONENTS, RELEASES, TESTS
from .signals import all_clusters, tokens


def suite(extra: list[dict]) -> list[dict]:
    keys = ("id", "component", "title", "minutes", "critical", "flaky", "tags")
    return [dict(zip(keys, t, strict=True)) for t in TESTS] + extra


def covering(cluster: dict, tests: list[dict]) -> list[str]:
    """Tests in the same component that share at least two words with the reports."""
    words = set().union(*(set(tokens(r["text"])) for r in cluster["reports"]))
    return [t["id"] for t in tests if t["component"] == cluster["component"] and (t.get("cluster") == cluster["id"] or len(words & set(tokens(t["tags"]))) >= 2)]


def risk(component: str, release: dict, clusters: list[dict]) -> dict:
    weight = COMPONENTS[component][2]
    lines = sum(n for c, _, n in release["changes"] if c == component)
    reports = sum(c["count"] for c in clusters if c["component"] == component)
    churn = min(lines / 100, 4) if lines else 0
    return {"component": component, "name": COMPONENTS[component][0], "lines": lines, "reports": reports, "weight": weight, "score": round(weight * (churn + reports * 0.5), 1)}


def plan(release_id: str, budget: int, extra: list[dict]) -> dict:
    release = RELEASES[release_id]
    clusters = all_clusters()
    tests = suite(extra)
    changed = {c for c, _, _ in release["changes"]}
    risks = {c: risk(c, release, clusters) for c in COMPONENTS}

    def priority(t):
        return (not (t["critical"] or t.get("cluster")), t["component"] not in changed, t["flaky"], -risks[t["component"]]["score"], t["id"])

    used, selected, skipped = 0, [], []
    for t in sorted(tests, key=priority):
        in_scope = t["component"] in changed or t["critical"] or bool(t.get("cluster"))
        if in_scope and used + t["minutes"] <= budget:
            used += t["minutes"]
            why = "escaped defect" if t.get("cluster") else "changed code" if t["component"] in changed else "critical member path"
            selected.append({**t, "why": why})
        else:
            skipped.append({**t, "why": f"over the {budget} minute budget" if in_scope else "component not changed, not critical"})
    ran = {t["id"] for t in selected}

    bare = sorted(COMPONENTS[c][0] for c in changed if not any(t["component"] == c and not t["flaky"] for t in selected))
    cut = sorted(t["id"] for t in skipped if t["critical"])
    untested, unfixed = [], []
    for c in clusters:
        if c["severity"] > 2 or c["component"] not in changed:
            continue
        approved = [t["id"] for t in extra if t["cluster"] == c["id"]]
        if not set(approved) & ran:
            untested.append(c["id"])
        if c["severity"] == 1 and c["component"] not in release["fixes"]:
            unfixed.append(c["id"])

    def criterion(name, bad, ok, fail):
        return {"name": name, "pass": not bad, "detail": ok if not bad else f"{fail}: {', '.join(bad)}"}

    criteria = [
        criterion("Every changed component has a stable test in the run", bare, "all covered", "no stable test run for"),
        criterion("Every critical member path is run", cut, "all run", "cut by the time budget"),
        criterion("Each open Sev 1 or 2 report on changed code has a new regression test in the run", untested, "none open without one", "no regression test for"),
        criterion("No open Sev 1 on changed code without a fix in this release", unfixed, "none", "not fixed here"),
    ]
    return {
        "release": release_id,
        "title": release["title"],
        "changes": [{"component": COMPONENTS[c][0], "file": f, "lines": n} for c, f, n in release["changes"]],
        "budget": budget,
        "minutes": used,
        "full_suite_minutes": sum(t["minutes"] for t in tests),
        "selected": selected,
        "skipped": skipped,
        "risks": sorted((r for r in risks.values() if r["score"]), key=lambda r: -r["score"]),
        "criteria": criteria,
        "decision": "GO" if all(c["pass"] for c in criteria) else "HOLD",
    }
