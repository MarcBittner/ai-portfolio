import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from policy_rollout.__main__ import main
from policy_rollout.main import app

web = TestClient(app, raise_server_exceptions=False)
SAMPLE = Path(__file__).resolve().parents[1] / "src/policy_rollout/sample"
RIVER = "data-prod/river-gauges-prod/cluster-policies"


def check(**body):
    return web.post("/api/check", json=body)


def own(**change):
    return web.get("/api/example").json() | change


def test_page_and_health():
    assert web.get("/health").json() == {"status": "ok"}
    for path in ("/", "/app.js", "/style.css", "/icon.svg"):
        got = web.get(path)
        assert got.status_code == 200 and "default-src 'self'" in got.headers["content-security-policy"]


def test_the_server_keeps_nothing_between_visitors():
    first = check(decisions={RIVER: {"route": "override"}}).json()
    second = check().json()
    assert first["summary"]["ships"] == 4 and second["summary"]["ships"] == 3
    assert first["untouched_plan"] == second["untouched_plan"] == second["summary"]


def test_own_files_as_text_give_the_same_answer_as_the_sample():
    files = own()
    texts = {k: json.dumps(v) if k != "unit" else v for k, v in files.items()}
    got = check(workspaces=[texts]).json()
    assert got["summary"]["refused"] == 3 and got["own"] is True
    assert got["units"][0]["recommended"] == "override"


def test_the_apply_time_changes_what_breaks_first():
    got = check(apply_at="2027-01-15T02:00").json()
    unit = next(u for u in got["units"] if u["unit"] == RIVER)
    assert unit["first"] == "2027-01-15T06:00:00+00:00"


@pytest.mark.parametrize(
    "body",
    [
        "", "[]", "{", "null", '{"apply_at": "soon"}', '{"apply_at": "9999-12-31T23:59:59-10:00"}',
        '{"workspaces": []}', '{"workspaces": [1]}', '{"workspaces": [{"unit": "a"}]}',
        '{"workspaces": [{"unit": "a", "plan": "", "jobs": "[]"}]}',
        '{"workspaces": [{"unit": "a", "plan": "nonsense", "jobs": "[]"}]}',
        '{"workspaces": [{"unit": "a", "plan": "{}", "jobs": "[1]"}]}',
        '{"workspaces": [{"unit": "a", "plan": "{}", "jobs": "[]", "groups": "[1]"}]}',
        '{"x": NaN}', '{"x": 1e999}', "[" * 100_000,
    ],
)  # fmt: skip
def test_wrong_input_gets_a_sentence(body):
    got = web.post("/api/check", content=body)
    assert got.status_code == 422 and got.json()["error"].endswith((".", "}."))


def test_a_file_that_is_no_plan_is_held_with_a_reason():
    got = check(workspaces=[own(plan={})]).json()
    assert got["summary"]["held"] == 1 and "not plan JSON" in got["errors"][0]["error"]


def _mutations():
    junk = [None, 1, "x", [], {}, [None], {"a": None}, -1.5, True, "\ud800"]
    for key in ("settings", "job_id", "run_as_user_name"):
        for value in junk:
            yield lambda j, k=key, v=value: j.__setitem__(k, v)
    for key in ("job_clusters", "tasks", "schedule", "deployment", "continuous", "trigger", "run_as", "name"):
        for value in junk:
            yield lambda j, k=key, v=value: j["settings"].__setitem__(k, v)
    for key in ("node_type_id", "autoscale", "custom_tags", "policy_id", "aws_attributes", "spark_version"):
        for value in junk:
            yield lambda j, k=key, v=value: j["settings"]["job_clusters"][0]["new_cluster"].__setitem__(k, v)


def test_odd_job_files_never_cause_a_server_error():
    seen = set()
    for change in _mutations():
        files = own()
        change(files["jobs"][1])
        fixes = {"2102": {"values": {"main|node_type_id": "m5d.2xlarge", "main|autoscale.max_workers": "x"}}}
        body = json.dumps({"workspaces": [files], "decisions": {RIVER: {"fixes": fixes, "route": "fix_first"}}})
        got = web.post("/api/check", content=body)
        seen.add(got.status_code)
        assert got.status_code in (200, 422), got.text
    assert seen == {200, 422}


@pytest.mark.parametrize(
    "d",
    [
        1, "x", [], {RIVER: 1}, {RIVER: {"fixes": 1, "looked": 1, "route": []}},
        {RIVER: {"fixes": {"2103": {"values": {"main|a.b.c": [], "main|": 1, "zz|q": "1"}}}}},
    ],
)  # fmt: skip
def test_odd_decisions_are_ignored(d):
    got = check(decisions=d)
    assert got.status_code == 200 and got.json()["summary"]["ships"] == 3


def test_too_large():
    assert web.post("/api/check", content=b" " * 2_100_000).status_code == 422


def test_command_line(tmp_path, capsys):
    plans, inventory = str(SAMPLE / "plans"), str(SAMPLE / "inventory.json")
    args = ["--plans", plans, "--inventory", inventory, "--at", "2027-01-14T16:00:00+00:00"]
    assert main(args) == 1
    out = capsys.readouterr().out
    assert "HOLD  data-prod/river-gauges-prod" in out and "SHIP  data-prod/land-cover-prod" in out
    assert main([*args, "--markdown"]) == 1
    assert "Release plan" in capsys.readouterr().out

    data = json.loads((SAMPLE / "inventory.json").read_text())
    clean = [u for u in data["workspaces"] if "land-cover" in u or "nonprod" in u]
    for unit in clean:
        (tmp_path / unit).mkdir(parents=True)
        (tmp_path / unit / "tfplan.json").write_text((SAMPLE / "plans" / unit / "tfplan.json").read_text())
    missing = ["--plans", str(tmp_path), "--inventory", inventory]
    assert main(missing) == 2
    assert "do not cover the same units" in capsys.readouterr().err
    (tmp_path / "inventory.json").write_text(
        json.dumps(data | {"workspaces": {u: data["workspaces"][u] for u in clean}})
    )
    assert main(["--plans", str(tmp_path), "--inventory", str(tmp_path / "inventory.json")]) == 0


def _heavy(rules, jobs, scripts=1):
    """One plan and job list built to cost as much as the size limit allows."""
    files = own()
    change = files["plan"]["resource_changes"][0]["change"]
    change["after"]["definition"] = json.dumps(rules)
    spec = {"policy_id": change["before"]["id"], "init_scripts": [{"a": "a" * 90}] * scripts, "x": "a" * 90}
    files["jobs"] = [
        {"job_id": n, "settings": {"job_clusters": [{"job_cluster_key": "m", "new_cluster": spec | {"n": n}}]}}
        for n in range(jobs)
    ]
    return files


@pytest.mark.parametrize(
    "files",
    [
        _heavy({f"f{n}": {"type": "unlimited"} for n in range(300)}, 300),
        _heavy({f"f{n}": {"type": "unlimited"} for n in range(20_000)}, 5),
        _heavy({"x": {"type": "allowlist", "values": ["v" * 1000] * 500}}, 300),
        _heavy({"x": {"type": "regex", "pattern": "(a?){90}b"}, "n": {"type": "regex", "pattern": "(.*){90}b"}}, 300),
        _heavy({f"init_scripts.*.{n}": {"type": "unlimited"} for n in range(200)}, 1, scripts=10_000),
    ],
)
def test_heavy_files_get_a_quick_answer(files):
    start = time.monotonic()
    got = check(workspaces=[files])
    assert got.status_code in (200, 422)
    assert time.monotonic() - start < 15 and len(got.content) < 4_000_000


def test_a_wrong_address_leads_back_to_the_page():
    got = web.get("/nowhere")
    assert got.status_code == 404 and '<a href="/">' in got.text and "detail" not in got.text
    assert web.get("/api/nowhere").json() == {"error": "There is nothing at this address."}
