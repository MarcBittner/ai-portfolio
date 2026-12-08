import pytest

from payapp import build, evals, mapping, narrate, parse, recon
from payapp.data import cents, usd


def run(sid, **kw):
    return recon.reconcile(parse.parse(build.scenario_text(sid)), map_lines=False, **kw)


def test_money_roundtrip():
    for v in (0, 5, 1234567, 99):
        assert cents(usd(v)) == v
    assert cents("(1,000.50)") == -100050


def test_clean_approves_with_no_findings():
    r = run("clean")
    assert r["decision"] == "approve" and r["findings"] == []
    assert r["figures"]["payment_due"] == r["figures"]["claimed_due"]


def test_billing_scenario_holds_on_each_seeded_check():
    got = {f["check"] for f in run("billing")["findings"]}
    assert {"LINE_MATH", "RETAINAGE", "OVERBILL", "PREV_LINE_MISMATCH"} <= got
    assert run("billing")["decision"] == "hold"


def test_changes_scenario():
    got = {f["check"] for f in run("changes")["findings"]}
    assert {"CO_NOT_APPROVED", "CO_UNKNOWN", "WAIVER_AMOUNT", "WAIVER_UNSIGNED"} <= got


@pytest.mark.parametrize("name", list(build.DEFECTS))
def test_each_defect_is_detected(name):
    app = parse.parse(build.render(build.with_defects([name])))
    got = {f["check"] for f in recon.reconcile(app, map_lines=False)["findings"]}
    assert name in got


def test_parser_rejects_garbage():
    with pytest.raises(parse.ParseError):
        parse.parse("hello")
    with pytest.raises(parse.ParseError):
        parse.parse(build.scenario_text("clean").replace("| 118,000.00 |", "| lots |"))
    with pytest.raises(parse.ParseError):
        parse.parse("x" * 30000)


def test_mapping_confident_and_ambiguous():
    assert mapping.classify("VAV boxes")["status"] == "confident"
    assert mapping.classify("VAV boxes")["code"] == "23 36 00"
    amb = mapping.classify("Balancing and commissioning")
    assert amb["status"] == "ambiguous" and "23 05 93" in amb["candidates"]
    assert mapping.classify("qwertyuiop")["status"] == "unmapped"


def test_model_may_only_pick_a_candidate(monkeypatch):
    from payapp import llm

    def fake(sys, prompt, max_tokens=12, visitor=""):
        return llm.Reply("99 99 99", "fallback", "m", "small model")

    monkeypatch.setattr(llm, "chat", fake)
    r = mapping.resolve("Balancing and commissioning")
    assert r["by"] == "rules-fallback" and r["flag"] and r["code"] in ("01 77 00", "23 05 93")

    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("23 05 93", "fallback", "m", "small model"))
    r = mapping.resolve("Balancing and commissioning")
    assert r["by"] == "model" and r["code"] == "23 05 93"


def test_model_unavailable_is_flagged_not_hidden(monkeypatch):
    from payapp import llm

    def boom(*a, **k):
        raise llm.Unavailable("offline")

    monkeypatch.setattr(llm, "chat", boom)
    r = mapping.resolve("Roof equipment startup")
    assert r["by"] == "rules-fallback" and r["flag"]


def test_summary_figures_are_checked(monkeypatch):
    from payapp import llm

    res = run("billing")
    res["summary"] = None
    ok_text = f"Hold it: due is ${usd(res['figures']['payment_due'])}."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(ok_text, "free", "m", ""))
    assert narrate.summarize(res)["by"] == "model"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Pay $123,456.78 now.", "free", "m", ""))
    s = narrate.summarize(res)
    assert s["by"] == "template" and "123,456.78" in s["note"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("The ERP shows 77,777 billed.", "free", "m", ""))
    assert narrate.summarize(res)["by"] == "template"
    assert narrate.check_text("Line 4 on 2026-10-31 is over.", narrate.allowed_figures(res))[0]


def test_eval_gate_passes_and_fails_when_a_check_is_off():
    assert evals.run()["passed"]
    for chk in recon.CHECKS:
        if chk in build.DEFECTS:
            assert not evals.run((chk,))["passed"], chk
