import ast
import json
from pathlib import Path

import pytest

SRC = Path(__file__).parents[1] / "src" / "scrapcause"
CHANGED = "The line has changed since you were asked. Ask again."


def test_nothing_is_written_before_the_yes(service):
    run = service.find("a", None)
    assert run["proposal"]["to"] == 18.0 and run["proposal"]["from"] == 16.9
    assert service.machine("a")["puller"] == 16.9
    assert service.pending("a")


def test_yes_writes_once_reads_back_and_shows_the_predicted_wall(service):
    token = service.find("a", None)["proposal"]["token"]
    done = service.decide("a", token, True, "")
    assert done["written"] and done["read_back"] == 18.0 and done["predicted_wall"] == 0.25
    again = service.decide("a", token, True, "")
    assert not again["written"] and service.writes("a") == 1


def test_the_yes_survives_a_restart(service, tmp_path):
    from scrapcause.service import Service

    token = service.find("a", None)["proposal"]["token"]
    later = Service(tmp_path, fresh=False)
    assert later.decide("a", token, True, "")["written"]


def test_after_the_yes_nothing_more_is_proposed(service):
    service.decide("a", service.find("a", None)["proposal"]["token"], True, "")
    assert service.find("a", None)["proposal"] is None and service.writes("a") == 1


def test_no_is_kept_with_its_reason_and_changes_nothing(service):
    token = service.find("a", None)["proposal"]["token"]
    done = service.decide("a", token, False, "Check the gauge first")
    assert not done["written"] and service.machine("a")["puller"] == 16.9
    assert service.runlog("a")["decision"]["reason"] == "Check the gauge first"


@pytest.mark.parametrize("change", ["order_id='WO-9999'", "puller=17.0", "revision='D'", "asked_ago=31"])
def test_the_line_is_looked_at_again_after_the_yes(service, change):
    token = service.find("a", None)["proposal"]["token"]
    service.disturb("a", change)
    done = service.decide("a", token, True, "")
    assert not done["written"] and done["message"] == CHANGED and service.writes("a") == 0


def test_the_server_checks_the_range_itself(service):
    from scrapcause.write import write_puller

    for value in (24.0, 14.0, float("nan")):
        with pytest.raises(ValueError):
            write_puller(service.db, "a", value, released=18.0, band=(15.0, 21.0))


def test_two_visitors_do_not_see_each_other(service):
    token = service.find("a", None)["proposal"]["token"]
    service.decide("a", token, True, "")
    assert service.machine("b")["puller"] == 16.9
    assert not service.decide("b", token, True, "")["written"]
    service.reset("a")
    assert service.machine("a")["puller"] == 16.9


@pytest.mark.parametrize("missing", ["log", "order", "procedure"])
def test_without_a_record_there_is_no_proposal_and_the_page_says_what_would_settle_it(service, missing):
    run = service.find("a", missing)
    assert run["proposal"] is None and run["gap"]
    assert (run["cause"] == "not_settled") == (missing != "procedure")


def test_only_the_step_after_the_yes_can_reach_the_write():
    users = []
    for path in SRC.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and (node.module or "").endswith("write"):
                users.append(path.name)
    assert users == ["graph.py"]
    tree = ast.parse((SRC / "graph.py").read_text())
    calls = [
        f.name
        for f in ast.walk(tree)
        if isinstance(f, ast.FunctionDef)
        for n in ast.walk(f)
        if isinstance(n, ast.Name) and n.id == "write_puller"
    ]
    assert set(calls) == {"apply_node"}


def test_the_run_log_is_json(service):
    service.find("a", None)
    log = service.runlog("a")
    assert log["lines_read"] > 200 and 0 < log["lines_sent"] < 30 and log["checks"]
    json.dumps(log)
