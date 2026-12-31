import pytest
from fastapi.testclient import TestClient

from mrgate import __main__ as cli
from mrgate import samples
from mrgate.gate import FILE_NAMES
from mrgate.main import app

client = TestClient(app)
REQUESTS = {m["id"]: m["files"] for m in samples.merge_requests()}


def gate(files: dict) -> dict:
    answer = client.post("/api/gate", json=files)
    assert answer.status_code == 200, answer.text
    return answer.json()


def broken(result: dict) -> set[str]:
    return {p["name"] for p in result["promises"] if p["state"] == "broken"}


def test_main_branch_keeps_all_six_promises():
    result = gate(samples.MAIN)
    assert [p["state"] for p in result["promises"]] == ["holds"] * 6
    assert result["verdict"] == "passed"


def test_harmless_change_passes():
    assert gate(REQUESTS["resize"])["verdict"] == "passed"


@pytest.mark.parametrize(
    "request_id, names",
    [
        ("replica", {"Charting in the exam room", "Parent portal", "State vaccine registry reporting"}),
        ("copy-rule", {"Scanned chart documents", "Claims billing"}),
        ("secret", {"State vaccine registry reporting"}),
    ],
)
def test_breaking_change_is_blocked_and_the_repair_passes(request_id, names):
    result = gate(REQUESTS[request_id])
    assert result["verdict"] == "blocked"
    assert broken(result) == names
    fixed = client.post("/api/repair", json=REQUESTS[request_id]).json()
    assert gate(fixed["files"])["verdict"] == "passed"


def test_loosening_the_promise_does_not_pass_the_gate():
    files = dict(REQUESTS["replica"])
    files["recovery"] = files["recovery"].replace("lose_at_most: 15m", "lose_at_most: 30h").replace(
        "back_within: 4h", "back_within: 24h"
    )
    result = gate(files)
    assert result["verdict"] == "blocked"
    assert "loosens this promise" in result["comment"]


def test_removing_a_promise_is_blocked():
    files = dict(samples.MAIN)
    start = files["recovery"].index("  - name: Claims billing")
    files["recovery"] = files["recovery"][:start] + files["recovery"][files["recovery"].index("# From the last") :]
    assert broken(gate(files)) == {"Claims billing"}


def test_unreadable_file_names_the_file():
    answer = client.post("/api/gate", json={**samples.MAIN, "terraform": 'resource "aws_db_instance" {'})
    assert answer.status_code == 422
    assert answer.json()["detail"].count("main.tf") == 1


def test_command_line_exit_codes(tmp_path, capsys):
    for folder, files in (("main", samples.MAIN), ("mr", REQUESTS["replica"])):
        (tmp_path / folder).mkdir()
        for key, name in FILE_NAMES.items():
            (tmp_path / folder / name).write_text(files[key])
    assert cli.main([str(tmp_path / "main"), str(tmp_path / "mr")]) == 1
    assert "BLOCKED" in capsys.readouterr().out
    assert cli.main([str(tmp_path / "main"), str(tmp_path / "main")]) == 0
    assert cli.main([str(tmp_path / "main"), str(tmp_path / "nowhere")]) == 2
