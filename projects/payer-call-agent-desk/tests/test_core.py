import pytest

from payer_call import extract as ex
from payer_call import llm
from payer_call.agent import extract_pasted, identity_turn, run_call
from payer_call.data import BY_ID, PATIENTS, PAYERS, SCENARIOS
from payer_call.evaluate import run as run_eval
from payer_call.ivr import navigate, parse_menu, parse_speech_options, score
from payer_call.redact import leaks, redact, spoken_dob
from payer_call.speech import digit_word_runs, find_dates, money_values, words_to_int


def test_money_and_dates():
    assert [v for v, _ in money_values("paid $186.20 of the $240 billed")] == [186.2, 240.0]
    assert money_values("two hundred fifty dollars")[0][0] == 250.0
    assert money_values("four hundred twelve dollars and fifty cents")[0][0] == 412.5
    assert money_values("$1,850.00")[0][0] == 1850.0
    assert words_to_int("one hundred and five") == 105
    assert find_dates("valid through December 31st, 2026") == ["2026-12-31"]
    assert find_dates("effective 1/5/2024") == ["2024-01-05"]
    assert digit_word_runs("it is zero three zero three seven one", 6)


def test_menu_parsing_and_scoring():
    opts = parse_menu(PAYERS["northwind"]["nodes"]["pmenu"]["prompt"])
    assert [k for k, _ in opts] == ["1", "2", "3", "4", "9"]
    best = max(opts, key=lambda o: score(o[1], ["claim status", "claim"]))
    assert best[0] == "1"
    assert score("For claim appeals, press 2.", ["claim status", "claim"]) < 4
    assert parse_speech_options(PAYERS["cedar"]["nodes"]["root"]["prompt"]) == ["claim status", "eligibility", "prior authorization"]


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s["id"])
def test_every_phone_menu_connects_with_the_right_pushes(sc):
    r = navigate(sc["payer"], sc["call_type"], {"npi": "1", "member_id": "x", "dob": "d"})
    assert r["connected"] and r["misroutes"] == 0
    assert r["hold_s"] > 0


def test_menu_fails_safe_when_asked_for_data_the_agent_lacks():
    r = navigate("northwind", "claim_status", {"npi": "1"})
    assert not r["connected"] and any(e["kind"] == "fail" for e in r["events"])


def test_agent_gives_only_what_is_asked_and_declines_ssn():
    p = PATIENTS["p2"]
    text, given = identity_turn("I need the patient's name and the last four of the social security number.", p)
    assert given == ["name"] and "Social Security" in text and "CMU" not in text and "1971" not in text
    text, given = identity_turn("Please give me the member ID and the date of birth.", p)
    assert given == ["dob", "member_id"]


def test_redaction_known_and_pattern():
    p = PATIENTS["p1"]
    r = redact(f"Jordan Whitfield born {spoken_dob(p['dob'])}, member ID N W H 4 8 2 1 3 3 7 7, claim A 88213.", p, "A88213")
    for needle in ("Jordan", "Whitfield", "1984", "48213377", "88213"):
        assert needle not in r["text"].replace(" ", "")
    r2 = redact("patient Maria Delgado, date of birth 04/09/1979, SSN 123-45-6789, call 310-555-0142")
    assert "Delgado" not in r2["text"] and "1979" not in r2["text"] and "6789" not in r2["text"] and "0142" not in r2["text"]


def test_redaction_keeps_what_the_outcome_needs():
    r = redact("Your reference number is N W 7 7 3 1 2 0. Valid through December 31st, 2026. Paid $412.50.")
    assert "N W 7 7 3 1 2 0" in r["text"] and "December 31st, 2026" in r["text"] and "$412.50" in r["text"]


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s["id"])
def test_no_phi_in_model_view(sc):
    r = run_call(sc["id"])
    assert leaks(r["redaction"]["text"], PATIENTS[sc["patient"]], sc["claim"].get("number", "")) == []


def test_rules_handle_spelled_ids_and_corrections():
    assert ex.squash("number is N W 7 7 3 1 2 0.") == "number is NW773120."
    f = ex.rules_extract("claim_status", "That claim is paid. We paid $310.00 on October 28th. Oh wait, sorry, it's $301.00, not $310.00. Your reference number is CM-30255.")["fields"]
    assert f["amount_paid"] == 301.0 and f["ref_number"] == "CM-30255"
    f = ex.rules_extract("eligibility", "There is no active coverage. The plan was an HMO.")["fields"]
    assert f["coverage"] == "inactive" and f["plan_type"] == "HMO"


def test_negated_denial_conflicts_and_goes_to_review():
    r = run_call("su-claim-pending")
    assert r["review"] and any("disagree" in x for x in r["reasons"])
    assert r["fields"]["status"] == "denied"


def test_clean_call_is_auto_filed():
    r = run_call("nw-claim-paid")
    assert not r["review"] and r["fields"]["amount_paid"] == 412.5 and r["fields"]["ref_number"] == "NW-5521904"


def test_ssn_call_is_flagged_and_declined():
    r = run_call("ce-elig-ssn")
    assert r["asked_ssn"] and "ssn" not in r["disclosed"] and r["fields"]["coverage"] == "inactive"


def test_model_answers_are_validated_against_the_call():
    t = "REP: The claim was paid. The paid amount is $412.50. Your reference number is NW-5521904."
    ok, bad = ex.validate_model("claim_status", {"status": "paid", "amount_paid": 412.5, "ref_number": "NW5521904", "denial_code": "CO-45", "next_step": "bribe"}, t)
    assert ok == {"status": "paid", "amount_paid": 412.5, "ref_number": "NW5521904"}
    assert len(bad) == 2 and any("CO-45" in b for b in bad) and any("next_step" in b for b in bad)
    ok, bad = ex.validate_model("claim_status", {"amount_paid": 999.0}, t)
    assert ok == {} and bad


def test_decide_fills_blanks_but_never_overrides_rules():
    rules = {"fields": {"status": "paid", "amount_paid": None, "denial_code": None, "next_step": "none", "ref_number": "A-1234"}, "conflicts": []}
    d = ex.decide("claim_status", rules, {"status": "denied", "amount_paid": 5.0})
    assert d["fields"]["status"] == "paid" and d["fields"]["amount_paid"] == 5.0
    assert d["review"] and any("status" in r for r in d["reasons"])
    d = ex.decide("claim_status", {"fields": {"status": None, "ref_number": None}, "conflicts": []}, None)
    assert d["review"] and len(d["reasons"]) == 2


class _Stub:
    def __init__(self, text, tier="fallback"):
        self.text, self.tier, self.label = text, tier, "Qwen2.5 3B (CPU fallback)"


def test_model_path_with_stubbed_gateway(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _Stub('{"status":"pending","amount_paid":null,"denial_code":null,"next_step":"send_records","ref_number":"SU-2209015"}'))
    r = run_call("su-claim-pending", use_model=True)
    assert r["model"]["used"] and "Qwen" in r["model"]["label"]
    assert r["review"] and any("rules say 'denied', model says 'pending'" in x for x in r["reasons"])


def test_model_garbage_is_rejected_not_trusted(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _Stub("Sure! The claim looks fine."))
    r = run_call("nw-claim-paid", use_model=True)
    assert not r["model"]["used"] and "rejected" in r["model"]["label"] and not r["review"]


def test_pasted_call():
    r = extract_pasted("REP: That claim was denied, code CO-45. You can file an appeal. Your reference number is SU-4412090.\nAGENT: thanks", "claim_status", False)
    assert r["fields"]["denial_code"] == "CO-45" and r["fields"]["next_step"] == "appeal" and not r["review"]


def test_eval_gate_holds():
    e = run_eval()
    assert e["gate"]["pass"] and e["phi_leaks"] == 0 and e["calls"] == 12
    assert e["wrong_calls"] == e["wrong_calls_caught"] == 1
    assert {r["id"] for r in e["rows"] if not r["exact"]} == {"su-claim-pending"}


def test_scenarios_are_consistent():
    assert len({s["id"] for s in SCENARIOS}) == 12 and set(BY_ID) == {s["id"] for s in SCENARIOS}
    assert {s["payer"] for s in SCENARIOS} == set(PAYERS)


def test_busy_model_degrades_to_rules(monkeypatch):
    def busy(*a, **k):
        raise llm.LimitReached("busy")
    monkeypatch.setattr(llm, "chat", busy)
    r = run_call("nw-claim-paid", use_model=True)
    assert not r["model"]["used"] and "busy" in r["model"]["label"] and not r["review"]


def test_allowance_limit_still_raises(monkeypatch):
    def hourly(*a, **k):
        raise llm.LimitReached("hourly")
    monkeypatch.setattr(llm, "chat", hourly)
    with pytest.raises(llm.LimitReached):
        run_call("nw-claim-paid", use_model=True)
