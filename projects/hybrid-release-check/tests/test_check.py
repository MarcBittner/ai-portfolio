import json

import pytest
from fastapi.testclient import TestClient

from app.check import check, main, parse_recap
from app.main import app
from app.samples import SAMPLES

client = TestClient(app)
FIELDS = ("tested", "commit", "argo", "recap", "hosts")


def inputs(key):
    return {f: SAMPLES[key][f] for f in FIELDS}


def test_held_release_names_each_fault():
    r = client.post("/api/check", json=inputs("green")).json()
    text = "\n".join(r["reasons"])
    assert r["verdict"] == "HOLD"
    for part in ("orders-api-aks: sync is OutOfSync", "not the tested", "win-report-01: 1 task(s) failed",
                 "did not start", "win-report-02: expected, but the job never ran"):
        assert part in text
    assert "orders-api-eks" not in text
    assert "--limit win-report-01,win-report-02" in "\n".join(r["commands"])


def test_repaired_release_is_promoted_and_unhealthy_is_held():
    assert check(**inputs("fixed"))["verdict"] == "PROMOTE"
    text = "\n".join(check(**inputs("unhealthy"))["reasons"])
    assert "health is Degraded" in text and "lin-app-02: unreachable" in text


def test_a_tag_without_digest_or_another_commit_is_held():
    s = inputs("fixed")
    s["argo"] = s["argo"].replace("@sha256:", ":v2-", 1)
    assert "no digest" in "\n".join(check(**s)["reasons"])
    s = inputs("fixed") | {"commit": "0000000aaaa"}
    assert check(**s)["verdict"] == "HOLD"


def test_ignored_failure_warns_and_does_not_name_a_cause():
    hosts, why = parse_recap('TASK [x] *\nfatal: [a]: FAILED! => {}\n...ignoring\nPLAY RECAP *\n'
                             "a : ok=2 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=1\n")
    assert hosts["a"]["ignored"] == 1 and not why


def test_one_side_only_says_what_was_not_checked():
    r = check(recap=inputs("fixed")["recap"])
    assert r["verdict"] == "PROMOTE" and any("No cluster" in n for n in r["not_checked"])


@pytest.mark.parametrize("body,field", [
    ({}, "argo"), ({"argo": "{"}, "argo"), ({"argo": "[1]"}, "argo"), ({"recap": "hello"}, "recap"),
    ({"argo": SAMPLES["fixed"]["argo"], "tested": "repo:tag"}, "tested"), ({"hosts": 3}, "hosts"),
    ({"argo": "[" * 100000}, "argo")])
def test_wrong_input_names_the_field(body, field):
    res = client.post("/api/check", json=body)
    assert res.status_code == 400 and res.json()["field"] == field


def test_oversize_and_non_object():
    assert client.post("/api/check", content=b"x" * 200_001).status_code == 413
    assert client.post("/api/check", content=b"[]").status_code == 400


def test_odd_shapes_do_not_crash():
    argo = json.dumps([{"metadata": {"name": "a; rm -rf /"}, "status": {"resources": 5, "summary": "x"}}])
    r = check(tested=inputs("fixed")["tested"], argo=argo)
    assert r["verdict"] == "HOLD" and not any(";" in c for c in r["commands"])


def test_command_line_exit_codes(tmp_path, capsys):
    s = inputs("green")
    (tmp_path / "a.json").write_text(s["argo"])
    args = ["--tested", s["tested"], "--argo", str(tmp_path / "a.json")]
    assert main(args) == 1
    assert main(["--argo", str(tmp_path / "missing")]) == 2
    assert capsys.readouterr().out.startswith("HOLD")
