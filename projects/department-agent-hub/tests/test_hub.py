import pytest
from fastapi.testclient import TestClient

from agenthub.api import app, hub
from agenthub.catalog import LEVELS, MODELS
from agenthub.engine import Hub, Refused, verify


@pytest.fixture
def pilot():
    h = Hub()
    h.break_down("pilot", "CN", "omar")
    return h


def test_gated_actions_wait_for_a_person(pilot):
    assert pilot.tasks["contract"]["status"] == "approval"
    assert pilot.tasks["deposit"]["status"] == "approval"
    assert pilot.tasks["schedule"]["status"] == "waiting"


def test_only_the_named_role_approves_and_never_the_requester(pilot):
    with pytest.raises(Refused, match="Only a Finance controller"):
        pilot.decide("deposit", "raj", True)
    with pytest.raises(Refused, match="separation of duties"):
        pilot.decide("contract", "omar", True)
    assert pilot.audit[-1]["event"] == "approval.refused"
    pilot.decide("deposit", "lena", True)
    pilot.decide("contract", "sam", True)
    assert pilot.tasks["schedule"]["status"] == "approval"
    pilot.decide("schedule", "mia", True)
    assert all(t["status"] == "done" for t in pilot.tasks.values())


def test_requester_with_the_approver_role_is_still_refused():
    h = Hub()
    h.break_down("pilot", "CN", "lena")
    with pytest.raises(Refused, match="separation of duties"):
        h.decide("deposit", "lena", True)


def test_china_data_never_falls_back_to_another_region(pilot):
    assert pilot.tasks["scope"]["model"] == "china-region"
    pilot.break_down("pilot", "CN", "omar")
    pilot.set_model("china-region", False, "noor")
    pilot.break_down("pilot", "CN", "omar")
    assert pilot.tasks["scope"]["status"] == "blocked"
    assert pilot.tasks["scope"]["model"] is None
    pilot.set_model("china-region", True, "noor")
    assert pilot.tasks["scope"]["status"] == "done"


def test_every_routed_model_is_cleared_for_the_data(pilot):
    models = {m["id"]: m for m in MODELS}
    for task in pilot.tasks.values():
        if task["model"]:
            model = models[task["model"]]
            assert model["region"] == task["region"]
            assert LEVELS.index(model["max_level"]) >= LEVELS.index(task["level"])


def test_switching_a_model_reroutes_open_work_only(pilot):
    done_with = pilot.tasks["order"]["model"]
    assert done_with == "cloud-enterprise"
    pilot.set_model("cloud-enterprise", False, "noor")
    assert pilot.tasks["order"]["model"] == done_with
    pilot.set_model("own-cloud", False, "noor")
    assert pilot.tasks["deposit"]["status"] == "blocked"


def test_other_departments_pass_status_not_data(pilot):
    received = pilot.inbox("mia")
    schedule = next(t for t in received["tasks"] if t["id"] == "schedule")
    assert {tuple(sorted(d)) for d in schedule["from_other_departments"]} == {("decision", "department", "status")}


def test_audit_chain_detects_an_edit(pilot):
    assert verify(pilot.audit)["ok"]
    assert not pilot.tamper_check()["result"]["ok"]
    assert verify(pilot.audit)["ok"]
    pilot.audit[2]["detail"] = "edited"
    assert verify(pilot.audit) == {"ok": False, "rows": len(pilot.audit), "broken_at": 3}


def test_http_and_mcp_apply_the_same_rules():
    client = TestClient(app)
    hub.reset()
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.post("/api/goals", json={}).status_code == 200
    refused = client.post("/api/tasks/deposit/decision", json={"person": "raj"})
    assert refused.status_code == 403
    assert client.post("/api/goals", json={"playbook": "nope"}).status_code == 422

    def rpc(method, params=None):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).json()

    assert rpc("initialize")["result"]["serverInfo"]["name"] == "department-agent-hub"
    assert [t["name"] for t in rpc("tools/list")["result"]["tools"]] == ["list_my_tasks", "approve_task"]
    call = rpc("tools/call", {"name": "approve_task", "arguments": {"person": "raj", "task": "deposit"}})
    assert call["result"]["isError"]
    assert "attachment" in client.get("/api/audit.csv").headers["content-disposition"]
    assert rpc("nope")["error"]["code"] == -32601
