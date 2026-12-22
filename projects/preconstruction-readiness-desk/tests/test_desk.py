import io

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from readiness import ai, rules
from readiness.api import app

client = TestClient(app)


def setup_function():
    client.post("/api/reset")


def by_id(board, package_id):
    return next(p for p in board["packages"] if p["id"] == package_id)


def codes(package_id):
    return [f["code"] for f in by_id(client.get("/api/board").json(), package_id)["findings"]]


def test_fill_and_loss_math():
    assert round(rules.conduit_fill(3, 1.15, 3.068), 3) == 0.422
    assert rules.loss_db(0.56, 4, 4) == 4.48


def test_blocked_package_cannot_be_released_until_every_finding_closes():
    assert codes("PKG-101") == ["BOM-REV", "BOM-QTY", "FILL", "LOSS", "RFI", "REDLINE", "PEER"]
    assert client.post("/api/packages/PKG-101/release").status_code == 409
    for code in codes("PKG-101"):
        assert client.post(f"/api/packages/PKG-101/fix/{code}").status_code == 200
    assert codes("PKG-101") == []
    board = client.post("/api/packages/PKG-101/release").json()
    assert by_id(board, "PKG-101")["released"]
    assert board["kpis"]["first_pass"] == 0
    assert len(board["log"]) == 7


def test_clean_package_counts_as_first_pass():
    assert client.post("/api/packages/PKG-103/release").json()["kpis"]["first_pass"] == 1


def test_reassignment_moves_hours_and_flags_specialty():
    before = {e["id"]: e for e in client.get("/api/board").json()["workload"]}
    assert before["rios"]["load"] > 100
    board = client.post("/api/packages/PKG-102/assign", json={"engineer": "lind"}).json()
    after = {e["id"]: e for e in board["workload"]}
    assert after["rios"]["assigned"] == before["rios"]["assigned"] - 18
    assert "PKG-102" in after["lind"]["specialty_gaps"]
    assert client.post("/api/packages/PKG-102/assign", json={"engineer": "nobody"}).status_code == 422


def test_excel_export():
    r = client.get("/api/review.xlsx")
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Findings", "Workload"]
    assert wb["Findings"]["A2"].value == "PKG-101"


def test_rfi_draft_is_checked():
    evidence = "Route 1,850 ft needs 2,035 ft"
    good = ai.draft_rfi("PKG-101", "x", "s", evidence,
                        chat=lambda *_: ("PKG-101 route 1850 ft needs 2035 ft. Confirm?", "model"))
    assert good["source"] == "model"
    bad = ai.draft_rfi("PKG-101", "x", "s", evidence, chat=lambda *_: ("PKG-101 costs $500. OK?", "model"))
    assert bad["source"] == "House template (no model)"
    assert "500" in bad["checked"]


def test_sample_findings_per_package():
    assert [codes(f"PKG-10{n}") for n in (2, 3, 4)] == [["BOM-QTY", "SUBMITTAL"], [], []]
