"""The shipped sample, with the outcome worked out by hand from its files."""

import json

from fixreach.engine import evaluate, run_plan, shortcut
from fixreach.sample import files
from fixreach.workspace import load

CODES = {
    "api-gateway": "promote", "auth-bridge": "promote", "graph-query": "unsynced",
    "ingest-worker": "rebuild", "notifier": "rebuild", "scheduler": "rebuild",
    "reasoning": "pinned", "tool-server": "pinned",
    "file-parser": "cache", "report-builder": "cache",
    "exporter": "unsigned", "search-indexer": "unproven",
    "audit-log": "ok", "web-app": "ok",
}


def exposed(state, state_name="exposed"):
    last = state.platform.environments[-1]
    return {s["name"] for s in evaluate(state)["services"] if s["cells"][last]["state"] == state_name}


def test_first_screen():
    state = load(files())
    report = evaluate(state)
    assert {s["name"]: s["code"] for s in report["services"]} == CODES
    assert report["headline"] == {"env": "customer", "exposed": 11, "unproven": 1, "total": 14, "oldest_days": 12,
                                  "today": "2026-12-24"}
    assert exposed(state, "unproven") == {"search-indexer"}


def test_shortcut_then_plan():
    after, _ = shortcut(load(files()))
    assert exposed(after) == {"reasoning", "tool-server", "file-parser", "report-builder", "exporter",
                              "graph-query"}
    fixed, steps = run_plan(after)
    assert exposed(fixed) == set() and exposed(fixed, "unproven") == set()
    assert not [s for s in steps if s["kind"] in ("cannot", "refused")]


def test_plan_from_the_start_needs_three_pull_requests_and_two_uncached_builds():
    fixed, steps = run_plan(load(files()))
    assert exposed(fixed) == set()
    assert sorted(s["service"] for s in steps if s["kind"] == "pr") == ["exporter", "reasoning", "tool-server"]
    assert sorted(s["service"] for s in steps if s.get("no_cache")) == ["file-parser", "report-builder"]


def test_a_step_that_clears_nothing_is_not_in_the_plan():
    edited = files()
    edited["scan.json"] = json.dumps({"Results": [{"Vulnerabilities": [
        {"VulnerabilityID": "NEW-1", "PkgName": "libpq5", "FixedVersion": "15.11-0+deb12u1"}]}]})
    _, steps = run_plan(load(edited))
    # Only the unidentified image is worth replacing: no newer libpq5 exists anywhere yet.
    assert [s["title"][:22] for s in steps if s["kind"] != "cannot"] == ["Promote search-indexer"]
    assert [s["service"].count(",") for s in steps if s["kind"] == "cannot"] == [12]
