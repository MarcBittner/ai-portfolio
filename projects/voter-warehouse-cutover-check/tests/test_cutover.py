from pathlib import Path

from fastapi.testclient import TestClient

from cutover.app import app
from cutover.warehouse import POLICY

client = TestClient(app)
ALL = "?fix=loader&fix=mask&fix=partition"
ROOT = Path(__file__).parents[1]


def test_original_port_is_blocked_three_ways():
    r = client.get("/api/report").json()
    assert r["blockers"] == ["loader", "mask", "partition"]
    parity = r["checks"]["loader"]
    assert parity["missing_rows"] == parity["old_rows"] - parity["new_rows"] > 0
    assert r["checks"]["mask"]["readable"] == {"phone": 4000, "email": 4000}
    assert client.post("/api/cutover").status_code == 409


def test_each_fix_clears_only_its_own_check():
    for fix in ["loader", "mask", "partition"]:
        blockers = client.get(f"/api/report?fix={fix}").json()["blockers"]
        assert fix not in blockers and len(blockers) == 2


def test_fixed_warehouse_cuts_over_with_repeatable_evidence():
    r = client.get("/api/report" + ALL).json()
    assert r["blockers"] == []
    assert r["checks"]["loader"]["new_rows"] == r["checks"]["loader"]["old_rows"]
    assert all(row["phone"] is None for row in r["checks"]["mask"]["sample"])
    first, second = (client.post("/api/cutover" + ALL).json() for _ in range(2))
    assert first == second and len(first["evidence_sha256"]) == 64


def test_trace_shows_a_dropped_row_and_then_its_load():
    attempt = client.get("/api/report").json()["example_attempt"]
    assert client.get(f"/api/trace/{attempt}").json()["loaded_from"] is None
    assert client.get(f"/api/trace/{attempt}?fix=loader").json()["loaded_from"].endswith(".csv")
    assert client.get("/api/trace/CA-999999").status_code == 404


def test_terraform_and_dataform_follow_the_same_policy():
    terraform = (ROOT / "infra/main.tf").read_text()
    assert "src/cutover/policy.json" in terraform
    dataform = (ROOT / "definitions/contact_attempts.sqlx").read_text()
    assert f'partitionBy: "{POLICY["contact_attempts"]["partition_column"]}"' in dataform
    assert 'uniqueKey: ["attempt_id"]' in dataform
