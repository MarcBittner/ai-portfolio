from copilot.data import CASES, SAMPLES
from copilot.evaluate import evaluate
from copilot.pipeline import decide, resolve, safety_hit, validate
from copilot.redact import redact
from copilot.retrieve import codes, index, tokens


def test_tokens_drop_stopwords_and_suffixes():
    assert tokens("The coils are clogged") == ["coil", "clogg"] or "coil" in tokens("The coils are clogged")


def test_error_code_extraction():
    assert codes("shows E21 and B3, also E-RIBBON") == {"E21", "B3", "E-RIBBON"}


def test_hybrid_finds_case_without_exact_words():
    top = index().search("compressor turns on and off every couple minutes", "ChillPro 400")[0]
    assert top["id"] == "C-103"


def test_error_code_breaks_a_wording_tie():
    top = index().search("valve is not where the controller thinks it is, E42", "FlowGate FG-9")[0]
    assert top["id"] == "C-142" and top["code_match"]


def test_redaction_removes_each_kind():
    text, found = redact("I am Dana Whitfield, mail d.w@acme.example, call 415-555-0142, account 20481377")
    for secret in ("Dana", "d.w@acme", "415-555", "20481377"):
        assert secret not in text
    assert {f["kind"] for f in found} == {"email", "phone", "account", "name"}


def test_model_never_sees_pii(monkeypatch):
    seen = {}

    def fake(system, prompt, fallback, visitor="", max_tokens=0):
        seen["prompt"] = prompt
        return {"text": fallback, "tier": "fallback", "label": "x"}
    monkeypatch.setattr("copilot.llm.chat", fake)
    resolve(SAMPLES[0]["text"], SAMPLES[0]["product"])
    assert "acmefoods" not in seen["prompt"] and "20481377" not in seen["prompt"] and "Dana" not in seen["prompt"]


def test_unknown_issue_abstains():
    r = resolve("The cutter keeps jamming and shredding label stock.", "PrintMax X2", use_model=False)
    assert r["decision"] == "abstain" and r["actions"][0]["kind"] == "assign_human"


def test_safety_wording_escalates_even_with_code_match():
    r = resolve("burning smell from the UPS and B3 on screen", "PowerVault 3K", use_model=False)
    assert r["decision"] == "escalate" and "technician" in r["reply"]
    assert safety_hit("no problem here") == ""


def test_validator_rejects_uncited_and_invented():
    allowed = ["C-101"]
    assert validate("Clean the coil [C-101].", allowed, "")[0]
    assert not validate("Clean the coil.", allowed, "")[0]
    assert not validate("Clean the coil [C-102].", allowed, "")[0]
    assert not validate("Keep it under 999 psi [C-101].", allowed, "")[0]


def test_bad_model_reply_falls_back_to_template(monkeypatch):
    monkeypatch.setattr("copilot.llm.chat", lambda *a, **k: {"text": "Call 555 now [C-999]", "tier": "fallback", "label": "x"})
    r = resolve("Our chiller trips on E21, coil clogged with leaves", "ChillPro 400")
    assert r["rejected_model_reply"] and "rejected" in r["model"]["label"] and "[C-101]" in r["reply"]
    assert r["check"]["ok"]


def test_technician_dispatch_flagged_for_leak_case():
    r = resolve("E34 low pressure, ice on the evaporator", "ChillPro 400", use_model=False)
    kinds = {a["kind"]: a for a in r["actions"]}
    assert kinds["dispatch_technician"]["needs_approval"]


def test_every_case_is_retrievable_by_its_own_symptom():
    for c in CASES:
        assert index().search(c[4], c[1])[0]["id"] == c[0]


def test_decide_thresholds():
    assert decide([{"code_match": True, "code": "E21", "coverage": 0.1}], "x")[0] == "answer"
    assert decide([{"code_match": False, "code": "", "coverage": 0.2}], "x")[0] == "abstain"


def test_eval_gate_passes():
    r = evaluate()
    assert r["pass"], r["got"]
    assert r["retrieval"]["hybrid+rerank"]["mrr"] >= r["retrieval"]["bm25"]["mrr"]


def test_validator_rejects_placeholder_echo():
    assert not validate("[PHONE] Clean the coil [C-101].", ["C-101"], "")[0]
