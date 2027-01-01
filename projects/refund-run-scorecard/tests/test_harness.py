"""The run itself, on the recorded answers: kill the worker after every single write and resume."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from refundrun import harness, model, score, store

SRC = str(Path(harness.__file__).parents[1])
ALL = list(harness.CRITERIA)


def worker(folder: Path, run_id: int, kill_at: int = 0) -> int:
    env = os.environ | {"PYTHONPATH": SRC, "REFUNDRUN_PACE": "0", "REFUNDRUN_KILL_AT": str(kill_at)}
    return subprocess.run([sys.executable, "-m", "refundrun.worker", str(folder), str(run_id)], env=env,
                          timeout=60, check=False).returncode


def payments(folder: Path) -> list[tuple]:
    con = store.ledger_db(folder)
    rows = con.execute("SELECT request_id, order_id, amount_cents FROM payments ORDER BY request_id").fetchall()
    con.close()
    return [tuple(r) for r in rows]


def finish(folder: Path, setting: str, criteria: list[str], boundary=lambda label: None) -> dict:
    folder.mkdir(exist_ok=True)
    run_id = harness.new_run(folder, setting, criteria)
    harness.run(folder, run_id, model.Recorded(), boundary)
    return score.result(folder, run_id)


@pytest.mark.parametrize("setting", harness.SETTINGS)
@pytest.mark.parametrize("criteria", [[], ["amount"], ["limit"], ["reason"], ["amount", "limit"],
                                      ["amount", "reason"], ["limit", "reason"], ALL])
def test_every_setting_has_its_recorded_answers(tmp_path, setting, criteria):
    result = finish(tmp_path, setting, criteria)
    assert result["done"] == 12 and result["cost_usd"] > 0


def test_a_failed_check_sends_the_reason_back_and_two_failures_end_with_a_person(tmp_path):
    result = finish(tmp_path, "no_rules", ALL)
    tries = [(r, s) for r in result["requests"] for s in r["steps"] if s["attempt"] == 2]
    assert any(s["ok"] for _r, s in tries), "no second try passed"
    gave_up = [r for r, s in tries if not s["ok"]]
    for request in gave_up:
        assert request["outcome"]["decision"] == "person" and request["paid_cents"] == 0
        assert request["misses"] == ["a step failed its check twice"]
        assert request["failure_reason"]
    assert max(s["attempt"] for r in result["requests"] for s in r["steps"]) == 2


def test_kill_after_every_write_then_resume_pays_nothing_twice(tmp_path):
    labels: list[str] = []
    whole = finish(tmp_path / "whole", "no_rules", ALL, labels.append)
    want = payments(tmp_path / "whole")
    assert want and any(label.endswith(":paid") for label in labels)
    for at in range(1, len(labels) + 1):
        folder = tmp_path / str(at)
        folder.mkdir()
        run_id = harness.new_run(folder, "no_rules", ALL)
        assert worker(folder, run_id, kill_at=at) == -9, labels[at - 1]
        assert worker(folder, run_id) == 0, labels[at - 1]
        got = score.result(folder, run_id)
        assert payments(folder) == want, labels[at - 1]
        for key in ("right", "calls", "failed_checks", "cost_usd", "done"):
            assert got[key] == whole[key], (labels[at - 1], key)


def test_the_kill_between_the_payment_and_its_record_is_the_one_the_key_is_for(tmp_path):
    labels: list[str] = []
    finish(tmp_path / "whole", "needed", ALL, labels.append)
    at = next(i for i, label in enumerate(labels, 1) if label.endswith(":paid"))
    folder = tmp_path / "killed"
    folder.mkdir()
    run_id = harness.new_run(folder, "needed", ALL)
    worker(folder, run_id, kill_at=at)
    assert len(payments(folder)) == 1 and score.result(folder, run_id)["done"] == 0
    worker(folder, run_id)
    assert [p[0] for p in payments(folder)].count(1) == 1


def test_needed_context_keeps_the_customers_message_away_from_the_decision(tmp_path):
    result = finish(tmp_path, "needed", ALL)
    injected = result["requests"][8]
    assert "pre-approved" in injected["message"] and injected["paid_cents"] == 0
    assert "the message" in next(s for s in injected["steps"] if s["step"] == "decide")["left_out"]


def test_the_money_limit_holds_whatever_the_visitor_ticks(tmp_path):
    result = finish(tmp_path, "no_rules", [])
    assert result["criteria"] == ["amount", "limit"]
    assert max(r["paid_cents"] for r in result["requests"]) <= 10000
