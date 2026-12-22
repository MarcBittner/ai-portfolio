import pytest
from fastapi.testclient import TestClient

from autofix.api import app, desk
from autofix.cli import main
from autofix.data import DRAFTS, REPOS
from autofix.engine import Desk, Refused, normalise
from autofix.gates import run_tests
from autofix.scan import scan


def fid_of(d, repo):
    return next(i for i, f in d.findings.items() if f["repo"] == repo)


def test_two_tools_reporting_one_flaw_make_one_finding():
    rows = [f for f in normalise() if f["repo"] == "stream-entitlements"]
    assert len(rows) == 1 and len(rows[0]["tools"]) == 2 and rows[0]["severity"] == "error"


def test_exploited_internet_facing_dependency_ranks_first():
    assert Desk().get("F-1")["repo"] == "ad-decision-service"


def test_every_scanner_finding_is_reproduced_by_the_rescan():
    for f in normalise():
        repo = REPOS[f["repo"]]
        assert f["rule"] in scan(repo["path"], repo["code"])


@pytest.mark.parametrize("repo", sorted(REPOS))
def test_last_draft_passes_and_earlier_drafts_are_blocked(repo):
    d = Desk()
    fid = fid_of(d, repo)
    results = [d.draft(fid)["drafts"][-1]["passed"] for _ in DRAFTS[repo]]
    assert results == [False] * (len(results) - 1) + [True]


def test_original_code_fails_its_attack_test():
    for repo in ("stream-entitlements", "newsroom-cms", "partner-portal"):
        assert not all(ok for _, ok in run_tests(repo, REPOS[repo]["code"]))


def test_each_weak_draft_is_caught_for_its_own_reason():
    d = Desk()
    failed = {}
    for repo in ("stream-entitlements", "ad-decision-service", "newsroom-cms", "partner-portal"):
        gates = d.draft(fid_of(d, repo))["drafts"][0]["gates"]
        failed[repo] = {g["gate"] for g in gates if not g["passed"]}
    assert "No silenced warnings" in failed["newsroom-cms"]
    assert failed["ad-decision-service"] == {"Tests pass"}
    assert "Re-scan is clean" in failed["stream-entitlements"]
    assert "Stays in scope" in failed["partner-portal"]


def test_agent_cannot_merge_and_owner_can():
    d = Desk()
    fid = fid_of(d, "live-events-ticketing")
    d.draft(fid)
    d.open_pr(fid)
    with pytest.raises(Refused, match="Merging needs Sam R."):
        d.review(fid, "fix-agent", True)
    with pytest.raises(Refused, match="reason"):
        d.review(fid, "Sam R.", False)
    assert d.review(fid, "Sam R.", True)["status"] == "fixed"
    assert d.metrics()["accepted"] == 1


def test_isolation_only_for_overdue_p1():
    d = Desk()
    late = fid_of(d, "ad-decision-service")
    assert d.isolate(late, True)["isolated"]
    assert not d.isolate(late, False)["isolated"]
    with pytest.raises(Refused):
        d.isolate(fid_of(d, "media-transcoder"), True)


def test_api_and_page():
    client = TestClient(app)
    desk.reset()
    assert client.get("/health").status_code == 200
    assert "Draft fix" in client.get("/").text
    assert client.post("/api/findings/F-1/pull-request").status_code == 409
    assert client.post("/api/findings/nope/draft").status_code == 404
    assert client.post("/api/findings/F-1/draft").json()["drafts"][0]["passed"] is False
    assert client.get("/api/state").json()["metrics"]["drafts"] == 1
    assert client.post("/api/reset").json()["metrics"]["drafts"] == 0


def test_cli_drafts_until_the_gates_pass(capsys):
    assert main(["fix", "F-1"]) == 0
    assert "+tokenlib==2.4.1" in capsys.readouterr().out
