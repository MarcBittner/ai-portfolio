from review_gate import evaluate, gate
from review_gate.samples import SAMPLES

BY = {s["id"]: s for s in SAMPLES}


def run(cid):
    s = BY[cid]
    return gate.review(s["diff"], s["title"], s["claims"])


def test_sql_injection_sent_back_with_line():
    r = run("C-01")
    hit = next(f for f in r["findings"] if f["rule"] == "SEC-SQL")
    assert r["verdict"] == "SEND_BACK" and hit["line"] == 17 and hit["path"] == "api/orders.py"
    assert any(x["rules"] == ["SEC-SQL"] for x in r["diff"] if x["t"] == "add")


def test_clean_change_with_tests_accepted():
    r = run("C-02")
    assert r["verdict"] == "ACCEPT" and r["findings"] == [] and r["agent_prompt"] == ""


def test_disabled_and_removed_tests():
    rules = {f["rule"] for f in run("C-04")["findings"]}
    assert {"TST-SKIP", "TST-REMOVED"} <= rules


def test_unbacked_test_claim_and_swallowed_error_need_a_person():
    r = run("C-06")
    assert {"TST-CLAIM", "COR-EXCEPT", "COR-MUTDEF"} <= {f["rule"] for f in r["findings"]}
    assert r["verdict"] == "HUMAN_REVIEW"


def test_owned_path_never_auto_accepted():
    r = run("C-07")
    assert r["findings"] == [] and r["verdict"] == "HUMAN_REVIEW" and "auth/session.py" in r["why"][0]


def test_low_only_is_followup_and_secret_is_redacted():
    assert run("C-05")["verdict"] == "ACCEPT_WITH_FOLLOWUP"
    sec = next(f for f in run("C-08")["findings"] if f["rule"] == "SEC-SECRET")
    assert "4f9a1c7d" not in sec["text"]


def test_agent_prompt_lists_every_finding():
    r = run("C-08")
    assert r["agent_prompt"].count("\n") == len(r["findings"])


def test_note_validator():
    r = run("C-01")
    files, fs = [], r["findings"]
    good = "SEC-SQL in orders.py line 17 builds the statement from the customer name, so the query can be rewritten by the caller. Fix it first."
    assert gate.valid_note(good, fs, files) is None
    assert gate.valid_note("I approve this change and orders.py is fine to ship, really it is good work today.", fs, files) == "makes the merge call itself"
    assert gate.valid_note("SEC-SQL in orders.py affects 9000 rows in the table so the query can be rewritten by the caller.", fs, files).startswith("states 9000")
    assert gate.valid_note("Looks like a problem in the code that someone should look at before anything else happens here.", fs, files) == "names no file with a finding"


def test_eval_gate_passes():
    e = evaluate.run()
    assert e["gate_passes"], [r for r in e["rows"] if not r["ok"]]
    assert e["clean_flagged"] == 0
