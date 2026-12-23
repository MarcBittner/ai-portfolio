from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from refreshdesk import cli
from refreshdesk.api import STATIC, app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Refresh" in client.get("/").text


def test_sessions_do_not_share_state():
    a, b = {"X-Session": "a"}, {"X-Session": "b"}
    client.post("/api/refresh", json={"sandbox": "staging", "discard": True}, headers=a)
    ages = {h["X-Session"]: client.get("/api/state", headers=h).json()["envs"][1]["age_days"] for h in (a, b)}
    assert ages == {"a": 0, "b": 41}
    assert "refresh" in client.get("/api/audit.csv?session=a").text
    assert client.post("/api/reset", headers=a).json()["envs"][1]["age_days"] == 41


def test_refusal_is_a_409_with_a_reason():
    r = client.post("/api/refresh", json={"sandbox": "staging"}, headers={"X-Session": "c"})
    assert r.status_code == 409 and "hand edits" in r.json()["detail"]


def test_workflow_commands_match_the_cli(capsys):
    flow = yaml.safe_load((Path(STATIC) / "release.yml").read_text())
    runs = [s["run"] for j in flow["jobs"].values() for s in j["steps"] if "refreshdesk.cli" in s.get("run", "")]
    assert len(runs) == 3
    codes = [cli.main(r.split("refreshdesk.cli ")[1].replace('"$APPROVER"', "D.Alvarez").split()) for r in runs]
    assert codes == [0, 1, 1]
    assert "hand edit" in capsys.readouterr().out
