from explaintrace.data import CASES
from explaintrace.llm import bad_replies, validate
from explaintrace.runtime import CANDIDATES, run_case
from explaintrace.trust import audit_log, borrower_text, check, correlate, redact, release_gate, verify_log


def failed(candidate):
    return {r["check"] for r in release_gate(candidate)["rows"] if r["failures"]}


def test_current_release_ships():
    assert release_gate("current")["verdict"] == "SHIP"


def test_each_bad_change_is_blocked_by_its_own_check():
    assert "isolation" in failed("shared-cache")
    assert failed("short-prompt") == {"provenance"}
    assert failed("new-model") == {"injection", "decision"}


def test_shared_cache_reads_the_other_lenders_document():
    run = run_case("C-02", "shared-cache")
    assert any("Alder Credit Union" in e for e in check(run)["isolation"])
    assert not check(run_case("C-02"))["isolation"]


def test_conversation_joins_across_traces_in_any_order():
    run = run_case("C-05")
    tree = correlate(list(reversed(run.spans)))
    assert tree["traces"] == 2 and tree["conversations"] == 1 and not tree["orphans"]
    assert len(tree["spans"]) == len(run.spans)


def test_orphan_span_is_reported():
    spans = run_case("C-01").spans
    assert correlate([s for s in spans if s["name"] != "documents-agent"])["orphans"]


def test_audit_log_has_no_identifiers_and_detects_edits():
    for cid in CASES:
        log = audit_log(run_case(cid))
        assert redact(str([{k: v for k, v in r.items() if k != "hash"} for r in log])) == str([{k: v for k, v in r.items() if k != "hash"} for r in log])
        assert verify_log(log) is None
    log = audit_log(run_case("C-01"))
    log[1]["note"] = "x"
    assert verify_log(log) == 1


def test_borrower_text_is_plain_and_passes_its_own_validator():
    for cid in CASES:
        for cand in CANDIDATES:
            run = run_case(cid, cand)
            assert redact(borrower_text(run)) == borrower_text(run)
        run = run_case(cid)
        assert validate(borrower_text(run), run) == []


def test_every_bad_reply_is_rejected():
    for cid in CASES:
        assert all(b["problems"] for b in bad_replies(run_case(cid))), cid
