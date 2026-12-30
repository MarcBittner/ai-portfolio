from fastapi.testclient import TestClient

from relcanary import gate
from relcanary.api import app

client = TestClient(app)


def test_small_connector_passes_the_total_and_is_caught_by_name():
    result = gate.replay("quiet", 5, 0.02, 50)
    assert result["verdict"] == "stop"
    assert result["broken"] == ["payroll-export"]
    assert result["total_minute"] is None
    assert result["each_minute"] == 25
    assert "payroll-export: live" in result["flags"]
    assert "chat-post: new" in result["flags"]


def test_shared_fault_rolls_everything_back_and_clean_promotes():
    shared = gate.replay("shared", 5, 0.02, 50)
    assert shared["total_minute"] is not None
    assert shared["whole"] and "roll the whole release back" in shared["note"]
    assert "new" not in shared["flags"].split("\n", 1)[1]
    assert gate.replay("clean", 50, 0.02, 50)["verdict"] == "promote"


def test_too_few_calls_holds_instead_of_passing():
    result = gate.replay("rare", 5, 0.02, 50)
    assert result["verdict"] == "hold"
    assert result["waiting"] == ["badge-provision"]
    assert "badge-provision: canary" in result["flags"]


def test_chance_failures_do_not_stop_a_release():
    assert gate.judge([("a", 50, 2, 5000, 50)], 0.02, 50)["verdict"] == "promote"


def test_own_counts_and_the_error_names_line_and_field():
    good = client.post("/api/judge", content="a,300,41,5700,55\nb,900,8,17100,160")
    assert good.json()["broken"] == ["a"]
    bad = client.post("/api/judge", content="a,300,41,5700,55\nb,10,11,100,1")
    assert bad.status_code == 422
    assert bad.json()["detail"] == "line 2, new_failures: more failures than new_calls"
    assert client.get("/api/replay?release=nope").status_code == 422


def test_pipeline_step_exit_codes(tmp_path, capsys):
    path = tmp_path / "c.csv"
    path.write_text("a,300,41,5700,55\n")
    assert gate.main([str(path)]) == 1
    path.write_text("a,3,0,57,0\n")
    assert gate.main([str(path)]) == 2
