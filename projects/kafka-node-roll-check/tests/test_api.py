import concurrent.futures as cf
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from noderoll.cli import main as cli
from noderoll.main import app

ROOT = Path(__file__).parents[1]
SAMPLES = ROOT / "src/noderoll/samples"
client = TestClient(app)


def check(levers=(), sample="ami", **params):
    return client.post("/api/check", json={"sample": sample, "levers": list(levers), "params": params})


def test_the_guided_path_finds_one_fault_after_the_other():
    first = check().json()
    assert first["verdict"] == "hold" and first["refused_partitions"] == 212
    assert first["reasons"][0]["kind"] == "clash" and first["reasons"][0]["fix"] == "wait_isr"
    second = check(["wait_isr"]).json()
    assert second["reasons"][0]["kind"] == "failed" and second["reasons"][0]["fix"] == "serial"
    assert second["refused_partitions"] == 6
    third = check(["wait_isr", "serial"]).json()
    assert third["reasons"][0]["kind"] == "topic" and third["reasons"][0]["fix"] == "fix_topics"
    assert check(["wait_isr", "serial", "fix_topics"]).json()["verdict"] == "go"


def test_at_a_quarter_of_the_load_the_groups_may_roll_together():
    fix = client.post("/api/fix", json={"sample": "ami", "params": {"load_pct": 25}}).json()
    assert fix["levers"] == ["wait_isr", "fix_topics"]
    assert set(client.post("/api/fix", json={"sample": "ami"}).json()["levers"]) == {"wait_isr", "serial", "fix_topics"}


def test_a_broker_ended_at_the_limit_is_a_cost_and_is_named():
    r = check(["wait_isr", "serial", "fix_topics"], sample="replace").json()
    killed = {e["broker"] for e in r["events"] if e["kind"] == "kill"}
    assert len(killed) == 3 and r["refused_partitions"] == 0
    assert r["verdict"] == "cost"
    text = " ".join(x["text"] for x in r["reasons"])
    assert "no drain waits as long" not in text
    assert all(str(b) in r["headline"] for b in killed)
    assert r["events"][r["focus"]]["kind"] == "kill"


def test_when_each_fix_has_a_cost_the_one_that_refuses_least_wins():
    fix = client.post("/api/fix", json={"sample": "replace", "params": {"load_pct": 25}}).json()
    assert fix["verdict"] == "cost"
    assert check(fix["levers"], sample="replace", load_pct=25).json()["refused_mb"] == 0


def test_brokers_that_never_catch_up_are_named_in_good_english():
    assert check(catchup_mbps=20).json()["headline"] == "Brokers 0, 1, 2, 3, 4 and 5 never catch up, so the roll cannot finish."


def test_an_unknown_address_leads_back_to_the_page():
    r = client.get("/nope")
    assert r.status_code == 404 and '<a href="/">' in r.text
    for path in ("/api/nope", "/api/check"):
        assert client.get(path).json()["errors"][0]["message"]


def test_own_files_give_the_same_answer_as_the_sample():
    own = {n: (SAMPLES / f).read_text() for n, f in
           {"plan": "plan-ami.json", "cluster": "cluster.json", "topics": "topics.txt", "rates": "rates.json"}.items()}
    assert client.post("/api/check", json={"own": own}).json() == check().json()


def test_files_are_given_for_a_cleared_roll_only():
    assert client.post("/api/files", json={"sample": "ami"}).status_code == 409
    files = client.post("/api/files", json={"sample": "ami", "levers": ["wait_isr", "serial", "fix_topics"]}).json()["files"]
    assert {"gate.sh", ".github/workflows/roll-brokers.yml", "reassign.json", "fix-topics.sh"} == set(files)


@pytest.mark.parametrize("body", [
    {"sample": "nope"}, {"sample": "ami", "levers": ["magic"]}, {"sample": "ami", "params": {"load_pct": 0}},
    {"sample": "ami", "params": {"slo_pct": 100}}, {"sample": "ami", "params": {"stop_s": -1}}, {}, [], "x",
    {"own": {"plan": "{", "cluster": "", "topics": "", "rates": ""}},
])
def test_wrong_requests_get_a_sentence(body):
    r = client.post("/api/check", json=body)
    assert r.status_code == 422
    assert all(e["message"] and e["source"] for e in r.json()["errors"])


def test_every_faulty_field_is_named_at_once():
    r = client.post("/api/check", json={"own": {"plan": "{", "cluster": "", "topics": "", "rates": ""}})
    assert [e["source"] for e in r.json()["errors"]] == ["plan", "cluster", "topics"]


def test_numbers_that_json_should_not_hold_are_refused():
    r = client.post("/api/check", content='{"sample": "ami", "params": {"load_pct": NaN}}', headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_a_body_over_the_limit_is_refused():
    r = client.post("/api/check", json={"own": {"plan": "x" * 9_000_000, "cluster": "", "topics": "", "rates": ""}})
    assert r.status_code == 413


def test_visitors_at_the_same_time_do_not_mix():
    with cf.ThreadPoolExecutor(8) as ex:
        out = list(ex.map(lambda i: check(["wait_isr", "serial"] if i % 2 else ["wait_isr", "serial", "fix_topics"]).json()["verdict"], range(16)))
    assert out == ["go", "hold"] * 8


def test_page_health_and_sample_answer():
    assert client.get("/health").json() == {"status": "ok"}
    assert "text/html" in client.get("/").headers["content-type"]
    assert json.loads(client.get("/api/sample/ami").json()["plan"])["resource_changes"]
    assert client.get("/api/sample/none").status_code == 404


ARGS = ["--plan", SAMPLES / "plan-ami.json", "--cluster", SAMPLES / "cluster.json", "--topics", SAMPLES / "topics.txt",
        "--rates", SAMPLES / "rates.json"]


def test_the_command_line_fails_a_build_on_hold(capsys, tmp_path):
    args = [str(a) for a in ARGS]
    assert cli(["check", *args]) == 1
    assert "HOLD" in capsys.readouterr().out
    assert cli(["check", *args, "--with", "wait_isr,serial,fix_topics", "--summary", str(tmp_path / "s.md")]) == 0
    assert "GO" in (tmp_path / "s.md").read_text()
    assert cli(["files", *args, "--with", "wait_isr,serial,fix_topics", "--out", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out/gate.sh").stat().st_mode & 0o100
    assert cli(["check", "--plan", "missing", *args[2:]]) == 2


def test_the_composite_action_runs_as_written(tmp_path):
    action = yaml.safe_load((ROOT / "action.yml").read_text())
    step = next(s for s in action["runs"]["steps"] if s["run"].startswith("noderoll"))
    given = {"plan": SAMPLES / "plan-ami.json", "cluster": SAMPLES / "cluster.json", "topics": SAMPLES / "topics.txt",
             "rates": SAMPLES / "rates.json", "safeguards": ""}
    values = {k: str(given.get(k, v.get("default", ""))) for k, v in action["inputs"].items()}
    env = {k: values[v.split("inputs.")[1].split(" ")[0]] for k, v in step["env"].items()}
    (tmp_path / "noderoll").write_text(f'#!/bin/sh\nexec {sys.executable} -m noderoll.cli "$@"\n')
    (tmp_path / "noderoll").chmod(0o755)
    summary = tmp_path / "summary.md"
    env |= {"PATH": f"{tmp_path}:/usr/bin:/bin", "PYTHONPATH": str(ROOT / "src"), "GITHUB_STEP_SUMMARY": str(summary)}
    r = subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], env=env, capture_output=True, text=True, check=False)
    assert r.returncode == 1, r.stderr
    assert "HOLD" in summary.read_text()
