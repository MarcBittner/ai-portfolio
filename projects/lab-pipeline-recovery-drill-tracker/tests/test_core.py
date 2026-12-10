import pytest

from drill import engine, ledger, narrative
from gw import make_gateway

D = engine.DRILL


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_scores():
    got = {i: (engine.score(d)["result"], [c["id"] for c in engine.score(d)["checks"] if not c["ok"]]) for i, d in D.items()}
    assert got == {"DR-041": ("passed", []), "DR-042": ("failed", ["rto"]), "DR-043": ("failed", ["checksum"]),
                   "DR-033": ("passed", []), "DR-044": ("failed", ["records"])}


def test_board_states():
    assert {r["id"]: r["state"] for r in engine.board()} == {
        "accession": "passed", "sequencer-ingest": "failed", "analysis": "failed", "report-release": "overdue", "lims-db": "failed"}


@pytest.mark.parametrize("did", D)
def test_code_summary_passes_its_own_checks(did):
    assert narrative.verify(D[did], narrative.template(D[did])) == []


@pytest.mark.parametrize("bad", narrative.BAD_DRAFTS, ids=lambda b: b["id"])
def test_bad_drafts_refused(bad):
    assert narrative.verify(D[bad["drill"]], bad["text"])


def test_operator_cannot_review_own_drill():
    with pytest.raises(ledger.Refused, match="second person"):
        ledger.Ledger().sign(D["DR-041"], "r. okafor", narrative.template(D["DR-041"]))


def test_failed_drill_needs_owner_and_future_date():
    log, text = ledger.Ledger(), narrative.template(D["DR-042"])
    with pytest.raises(ledger.Refused, match="owner"):
        log.sign(D["DR-042"], "A. Reviewer", text)
    with pytest.raises(ledger.Refused, match="after"):
        log.sign(D["DR-042"], "A. Reviewer", text, "B. Owner", "2026-01-01")
    assert log.sign(D["DR-042"], "A. Reviewer", text, "B. Owner", "2026-12-20")["corrective_actions"]


def test_chain_detects_edit_and_leaves_log_alone():
    log = ledger.Ledger()
    for did in ("DR-041", "DR-033"):
        log.sign(D[did], "A. Reviewer", narrative.template(D[did]))
    assert ledger.verify_chain(log.records)["intact"]
    assert ledger.tamper_test(log.records) == {
        "edit": "Changed the recovery time on DR-041 from 38 to 19 minutes (on a copy).",
        "intact": False, "broken_at": 1, "drill": "DR-041", "records": 2}
    assert ledger.verify_chain(log.records)["intact"]
    with pytest.raises(ledger.Refused, match="already"):
        log.sign(D["DR-041"], "A. Reviewer", narrative.template(D["DR-041"]))


def test_model_draft_accepted_when_it_matches(monkeypatch):
    srv = make_gateway(narrative.template(D["DR-044"]))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    assert narrative.write(D["DR-044"], True)["source"] == "model"


def test_model_draft_refused_when_it_lies(monkeypatch):
    srv = make_gateway("The Sequencer run ingest drill passed.")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = narrative.write(D["DR-042"], True)
    assert out["source"] == "code" and out["rejected"]["problems"]


def test_no_gateway_is_labelled():
    assert "No model answer" in narrative.write(D["DR-042"], True)["note"]
