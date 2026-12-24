"""The guided path, the files handed over, and input that must not break anything."""
import io
import json
import zipfile

import pytest
from conftest import AGENTS, SAMPLE, read
from fastapi.testclient import TestClient

from cutplan.graph import build, route
from cutplan.main import MAX_BODY, app

web = TestClient(app)


@pytest.fixture
def sample():
    return web.get("/api/sample").json()


def post(body, **change):
    return web.post("/api/plan", json={**body, **change})


def still_open(got):
    return [j["name"] for j in got["jewels"] if j["after"]]


def test_guided_path(sample):
    first = post(sample).json()
    assert first["days"] == 8.5 and len(first["changes"]) == 5 and still_open(first) == []
    assert [r["workload"] for r in first["stopped"]] == ["agents/quarter-export"]
    whole = post(sample, window=first["log"]["days"]).json()
    assert whole["days"] == 7.5 and still_open(whole) == ["Customer records"] and whole["stopped"] == []
    done = post(sample, window=90, days=whole["all_closed"]["days"]).json()
    assert done["days"] == 11.5 and still_open(done) == [] and done["stopped"] == []
    assert {j["name"]: len(j["before"]) for j in done["jewels"]} == {
        "Customer data key": 4, "Release signing key": 4, "Production database password": 3, "Customer records": 4}


def test_usual_clean_up_costs_more_and_leaves_ways_open(sample):
    tidy = post(sample, window=90).json()["tidy"]
    # Counted by hand in the sample: 18 permissions, 5 of them unused. 13 x 1 day + 5 x 0.5.
    assert tidy["permissions"] == 18 and tidy["days"] == 15.5
    assert tidy["open"] == ["Customer data key", "Release signing key", "Customer records"]


def test_handover_is_the_plan_and_holds_when_read_back(sample):
    got = web.post("/api/handover", json={**sample, "window": 90, "days": 12})
    assert got.headers["cache-control"] == "private, no-store" and got.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(got.content))
    assert {"handover/platform.md", "handover/support-tools.md", "handover/developer-tools.md"} <= set(z.namelist())
    # The moved release job can only take the release role once that role trusts its new name, so that comes first.
    order = z.read("handover/developer-tools.md").decode().split("## Order of work")[1]
    assert order.index("trust of an existing role") < order.index("start each once by hand") < order.index("cut the old")
    after = read(iam=z.read("after/iam-roles.json").decode(), cluster=z.read("after/cluster.yaml").decode())
    assert route(build(after), {f"wl:{a}" for a in AGENTS}, {f"jewel:{j}" for j in after.jewels}) is None
    before = read(iam=z.read("before/iam-roles.json").decode(), cluster=z.read("before/cluster.yaml").decode())
    assert before.iam == read().iam
    assert json.loads(z.read("change-record.json"))["days"] == 11.5


def test_nothing_to_hand_over_is_said(sample):
    assert web.post("/api/handover", json={**sample, "stolen": []}).status_code == 409


@pytest.mark.parametrize("change, words", [
    ({"iam": "{"}, "not valid JSON"),
    ({"iam": "[]"}, "RoleDetailList"),
    ({"iam": ""}, "empty"),
    ({"iam": "[" * 100_000}, "not valid JSON"),
    ({"cluster": "kind: ["}, "not valid YAML"),
    ({"cluster": "a: &a [1]\nb: *a"}, "aliases"),
    ({"cluster": "kind: Pod\nmetadata: {name: x}"}, "no pod template"),
    ({"cluster": "kind: Service\nmetadata: {name: x}"}, "no workload"),
    ({"log": "a,b\n1,2"}, "header line lacks"),
    ({"log": "day,workload,identity,action,resource,count\nyesterday,a,role/x,b,c,1"}, "line 2: day"),
    ({"log": "day,workload,identity,action,resource,count"}, "no rows"),
    ({"inventory": "crown_jewels: []"}, "crown_jewels"),
    ({"inventory": "- 1"}, "crown_jewels"),
    ({"window": 0}, "window"), ({"days": -1}, "days"), ({"approvals": "x"}, "approvals"),
    ({"stolen": ["agents/nobody"]}, "not a workload"),
])
def test_wrong_input_is_explained(sample, change, words):
    got = post(sample, **change)
    assert got.status_code == 422 and words in got.json()["errors"][0]


def test_what_would_make_the_answer_too_good_is_refused(sample):
    iam = json.loads(sample["iam"])
    iam["RoleDetailList"][0]["AttachedManagedPolicies"] = [{"PolicyName": "AdministratorAccess"}]
    assert "attached managed policies" in post(sample, iam=json.dumps(iam)).json()["errors"][0]
    iam = json.loads(sample["iam"])
    statement = iam["RoleDetailList"][0]["RolePolicyList"][0]["PolicyDocument"]["Statement"][0]
    statement["NotAction"] = statement.pop("Action")
    assert "NotAction" in post(sample, iam=json.dumps(iam)).json()["errors"][0]


def test_body_limits(sample):
    assert web.post("/api/plan", content=b"x" * (MAX_BODY + 1)).status_code == 413
    assert web.post("/api/plan", content=iter([b"{}"])).status_code == 411
    assert "over 300 KB" in post(sample, iam="x" * 300_001).json()["errors"][0]


def test_pages_and_health():
    assert web.get("/health").json() == {"ok": True}
    assert "Stolen agent cut planner" in web.get("/").text
    assert SAMPLE.exists()
