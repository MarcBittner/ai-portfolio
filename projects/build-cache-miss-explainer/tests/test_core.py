import pytest
from fastapi.testclient import TestClient

from cachewhy import core, reply, tickets
from cachewhy.__main__ import main
from cachewhy.api import app

client = TestClient(app)


def report(ticket_id):
    t = tickets.BY_ID[ticket_id]
    return core.analyze(t["dockerfile"], t["dockerignore"], core.Commit(t["changed"], t["changed_args"], t["cold"]))


@pytest.mark.parametrize("t", tickets.TICKETS, ids=lambda t: t["id"])
def test_each_ticket_gets_the_expected_root_cause(t):
    assert report(t["id"])["root_cause"] == t["expect"]


def test_source_change_no_longer_reinstalls_after_fix():
    r = report("reinstall")
    install = next(s for s in r["after"] if "npm ci" in s["text"])
    assert install["hit"]
    assert r["seconds_after"] < r["seconds_before"]
    assert "+COPY package.json package-lock.json ./" in r["diff"]


def test_changing_arg_is_moved_below_dependency_download():
    r = report("sha")
    assert all(s["hit"] for s in r["after"] if "go mod download" in s["text"] or "apt-get" in s["text"])
    assert not next(s for s in r["after"] if "go build" in s["text"])["hit"]
    lines = r["dockerfile_fixed"].splitlines()
    assert lines.index("ARG GIT_SHA") > lines.index("RUN go mod download")


def test_docs_only_commit_is_fully_cached_after_ignoring_noise():
    r = report("docs")
    assert r["seconds_after"] == 0


def test_cold_runner_is_fixed_by_a_shared_cache():
    r = report("cold")
    assert r["fixes"][0]["title"].startswith("Share the layer cache")
    assert r["seconds_after"] < r["seconds_before"]


def test_real_dependency_change_gets_no_invented_fix():
    r = report("bump")
    assert r["fixes"] == [] and r["diff"] == ""
    assert "working as intended" in reply.template(r)


def test_later_stage_rebuilds_when_it_copies_from_a_rebuilt_stage():
    assert any(s["cause"] == "stage" for s in report("sha")["before"])


def test_bad_dockerfile_gives_an_actionable_error():
    r = client.post("/api/analyze", json={"dockerfile": "FROM x\nRNU make"})
    assert r.status_code == 422 and "line 2" in r.json()["detail"]


def test_model_reply_with_invented_number_is_rejected():
    assert reply.check("It will take 7 seconds.", "line 3 takes 95 s") is not None
    assert reply.check("Line 3 takes 95 seconds.", "line 3 takes 95 s") is None


def test_api_serves_page_tickets_and_reply():
    assert client.get("/health").json()["tickets"] == 5
    assert "miss the cache" in client.get("/").text
    t = client.get("/api/tickets").json()[0]
    body = {k: t[k] for k in ("dockerfile", "dockerignore", "changed", "changed_args", "cold")}
    assert "line 3" in client.post("/api/reply", json=body).json()["text"]


def test_cli(tmp_path, capsys):
    (tmp_path / "Dockerfile").write_text(tickets.NODE)
    assert main([str(tmp_path / "Dockerfile"), "--changed", "src/a.ts"]) == 0
    assert "MISS" in capsys.readouterr().out
