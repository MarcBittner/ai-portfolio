import pytest
import yaml

from rehearsal import evaluate, llm, runbook
from rehearsal.faults import FAULTS, UNKNOWN, read_keywords


def test_keyword_reader_abstains_instead_of_picking_wrong():
    report = evaluate.run()
    assert report["wrong_picks"] == 0
    assert report["classes"][UNKNOWN] == {"cases": 2, "right": 2, "abstained": 0}
    assert read_keywords("lag, and how do we roll back?") == UNKNOWN


def test_model_answer_outside_the_set_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "call", lambda *a, **k: ("drop all tables", "fallback", "m"))
    out = llm.pick_fault("Run the happy path first")
    assert (out["fault"], out["by"]) == ("none", "keywords")


def test_offline_tier_is_not_presented_as_a_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "call", lambda *a, **k: ("data_drift", "offline", "echo"))
    assert llm.pick_fault("Run the happy path first")["by"] == "keywords"


RESULT = {"verdict": "NO-GO", "cause": "data_drift", "writes_acknowledged": 120, "longest_write_pause_ms": 40,
          "steps": [{"id": "verify", "ok": False, "evidence": "supporter differs"}]}


def test_client_note_with_an_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "call", lambda *a, **k: ("We guarantee 99999 percent uptime.", "fallback", "m"))
    out = llm.notice(RESULT)
    assert "99999" not in out["text"] and "rejected" in out["checked"]


def test_diagnosis_is_graded_against_the_measurement(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "call", lambda *a, **k: ("replica_lag", "fallback", "m"))
    assert llm.diagnose(RESULT)["agrees"] is False


def test_runbook_blocks_on_no_go_and_playbook_parses():
    book = runbook.build(RESULT)
    assert "Do not run this yet" in book["markdown"] and "FAILED in rehearsal" in book["markdown"]
    assert yaml.safe_load(book["ansible"])[0]["tasks"]
    assert set(FAULTS) >= {RESULT["cause"]}


@pytest.mark.parametrize("bad", ["", "x"])
def test_short_worry_reads_as_unknown(bad):
    assert read_keywords(bad) == UNKNOWN
