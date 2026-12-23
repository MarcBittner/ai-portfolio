from fastapi.testclient import TestClient

from oversharing import engine
from oversharing.app import app

client = TestClient(app)
SALARY = "What are the salary bands?"


def high():
    return [f["id"] for f in engine.audit([])["findings"] if f["severity"] == "High"]


def test_page_and_health():
    assert client.get("/health").status_code == 200
    assert "Before you switch on Copilot" in client.get("/").text


def test_sales_rep_sees_salaries_until_fixed():
    before = client.post("/api/ask", json={"person": "sam", "question": SALARY}).json()
    assert before["hits"][0]["file"] == "Salary bands 2027.xlsx"
    assert before["hits"][0]["verdict"] == "exposed"
    after = engine.ask("sam", SALARY, high())
    assert after["exposed"] == 0
    assert engine.ask("priya", SALARY, high())["hits"]


def test_guest_never_gets_all_staff_files():
    assert [h["file"] for h in engine.ask("dana", SALARY, [])["hits"]] == ["Board minutes November.docx"]
    assert engine.ask("dana", SALARY, ["board:guest"])["hits"] == []


def test_fixing_high_risks_makes_the_tenant_ready():
    assert engine.audit([])["ready"] is False
    after = engine.audit(high())
    assert after["ready"] is True
    assert set(after["exposed"].values()) == {0}


def test_detection_needs_a_valid_checksum():
    assert engine.detect("SIN 046 454 286") == ["Canadian Social Insurance Number"]
    assert engine.detect("card 4111 1111 1111 1111") == ["Credit card number"]
    assert engine.detect("order 123 456 789, ref 4111 1111 1111 1112") == []


def test_script_covers_each_chosen_fix_only():
    text = client.post("/api/script", json={"fixes": ["salary:everyone", "forecast:link"]}).text
    assert "spo-grid-all-users" in text and "Remove-PnPFileSharingLink" in text
    assert "Add-PnPFileSensitivityLabel" not in text


def test_every_fix_produces_a_command():
    for finding in engine.audit([])["findings"]:
        body = engine.script([finding["id"]])
        assert any(line.startswith(("Set-PnP", "Remove-PnP", "Add-PnP")) for line in body.splitlines()), finding["id"]


def test_unknown_input_is_rejected():
    assert client.post("/api/audit", json={"fixes": ["nope:link"]}).status_code == 422
    assert client.post("/api/ask", json={"person": "zed", "question": "x"}).status_code == 422
