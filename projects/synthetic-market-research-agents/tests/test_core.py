import os
import tempfile

os.environ["MRS_DB"] = os.path.join(tempfile.mkdtemp(), "mrs.db")
os.environ["LLM_GATEWAY_URL"] = ""

from fastapi.testclient import TestClient

from mrs import evaluate, guard, panel, report, simulate, store, study
from mrs.api import SAMPLES, app
from mrs.coding import code_answer, parse_model_codes

client = TestClient(app)


def _run(sample="clean", session="t-session", **kw):
    s = SAMPLES[sample]
    return study.run(s["brief"], s["price"], s["n"], s["vagueness"], session, **kw)


def test_panel_quota_matches_mix_and_is_deterministic():
    a, b = panel.source_panel(12), panel.source_panel(12)
    assert [r.id for r in a] == [r.id for r in b] and len(a) == 12
    assert len({r.segment for r in a}) == 5


def test_extract_max_price_forms():
    assert panel.extract_max_price("Up to $12.") == 12
    assert panel.extract_max_price("Around 9 bucks, no more.") == 9
    assert panel.extract_max_price("no number") is None


def test_coder_places_clear_and_abstains_on_vague():
    assert code_answer("I watch my budget, too much money")["theme"] == "price"
    assert code_answer("Hard to say, it depends")["theme"] is None


def test_model_codes_only_accepted_for_asked_ids_and_known_themes():
    out = parse_model_codes("R01: price\nR99: price\nR02: bogus\nR03: variety.", {"R01", "R02", "R03"})
    assert out == {"R01": "price", "R03": "variety"}


def test_refusal_happens_before_any_model_call(monkeypatch):
    called = []
    monkeypatch.setattr(study.llm, "chat", lambda *a, **k: called.append(1))
    out = _run("refuse")
    assert out["guard"]["verdict"] == "refuse" and not called


def test_small_panel_escalates():
    assert guard.check_brief("price test", 5)["verdict"] == "escalate"


def test_numbers_in_report_equal_computed_values():
    out = _run()
    a, f = out["analysis"], out["report"]["facts"]
    text = " ".join(out["report"]["code_sentences"])
    for v in (a["mean_intent"], a["top2_pct"], a["adoption_pct"], a["best_price"]):
        assert str(v) in text
    assert f["adoption_pct"] == a["adoption_pct"]


def test_injected_faulty_draft_is_caught():
    out = _run(inject_fault=True)
    removed = out["report"]["removed_by_verifier"]
    assert any("R99" in r["unknown_ids"] for r in removed)
    assert any(r["unverified_numbers"] for r in removed)
    kept = " ".join(out["report"]["model_sentences_kept"])
    assert "R99" not in kept


def test_verifier_keeps_true_sentences():
    facts = report.facts_for(_run()["analysis"])
    ids = {f"R{i:02d}" for i in range(1, 13)}
    ok = f"Mean intent is {facts['mean_intent']} out of 5 [R02]."
    assert report.verify(ok, facts, ids) == {"kept": [ok], "removed": []}


def test_offline_gateway_tier_is_not_accepted(monkeypatch):
    monkeypatch.setattr(study.llm, "chat", lambda *a, **k: {
        "ok": False, "tier": "offline", "label": "offline text", "text": "[offline] echo"})
    out = _run("ambiguous")
    assert out["model_coding"]["accepted"] == 0 and out["analysis"]["uncoded"] > 0
    assert out["report"]["model_sentences_kept"] == []


def test_model_codes_fill_open_rows(monkeypatch):
    def fake(system, prompt, visitor="", **k):
        if "ID: theme" in system:
            return {"ok": True, "tier": "free", "label": "free model",
                    "text": "\n".join(f"{ln.split(':')[0]}: price" for ln in prompt.splitlines())}
        return {"ok": False, "tier": "error", "label": "x", "text": ""}
    monkeypatch.setattr(study.llm, "chat", fake)
    out = _run("ambiguous")
    assert out["analysis"]["uncoded"] == 0
    assert any(t["coding"]["source"].startswith("model") for t in out["transcripts"])


def test_override_persists_changes_coding_and_is_audited():
    sid = "t-override-1"
    first = _run("ambiguous", session=sid, use_model=False)
    rid = next(t["id"] for t in first["transcripts"] if t["coding"]["theme"] is None)
    r = client.post("/api/override", json={"session": sid, "rid": rid, "theme": "health"})
    assert r.status_code == 200
    again = _run("ambiguous", session=sid, use_model=False)
    row = next(t for t in again["transcripts"] if t["id"] == rid)
    assert row["coding"]["theme"] == "health" and row["coding"]["source"] == "human override"
    assert any(a["action"] == "override" and rid in a["detail"] for a in store.audit(sid))


def test_override_rejects_unknown_theme():
    r = client.post("/api/override", json={"session": "t-x-1", "rid": "R01", "theme": "nope"})
    assert r.status_code == 422


def test_decision_is_audited():
    client.post("/api/decide", json={"session": "t-dec-1", "price": 12, "approve": True})
    assert any("approved" in a["action"] for a in store.audit("t-dec-1"))


def test_simulation_is_reproducible_and_price_sensitive():
    rows = [{"segment": s, "stated_max": m} for s, m in
            [("student", 8), ("busy_parent", 18), ("young_professional", 15), ("retiree", 11),
             ("remote_worker", 14)] * 3]
    a, b = simulate.simulate(rows), simulate.simulate(rows)
    assert a == b
    assert a["curve"][0]["adoption"] > a["curve"][-1]["adoption"]


def test_eval_reproduces_and_gates():
    assert evaluate.full() == evaluate.full()
    e = evaluate.full()
    assert e["coder"]["pass"] and e["drift"]["accuracy"] == 1.0


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "Synthetic market research" in client.get("/").text


def test_wrong_decimal_that_equals_a_panel_size_is_still_caught():
    facts = report.facts_for(_run()["analysis"])
    ids = {f"R{i:02d}" for i in range(1, 13)}
    bad = "Mean intent is 4.0 out of 5."
    assert report.verify(bad, {**facts, "mean_intent": 2.9}, ids)["removed"]


def test_headline_adoption_equals_curve_row():
    out = _run()
    row = next(c for c in out["simulation"]["curve"] if c["price"] == 14)
    a = out["analysis"]
    assert (a["adoption_pct"], a["adoption_lo"], a["adoption_hi"]) == (
        row["adoption_pct"], row["lo_pct"], row["hi_pct"])


def test_model_codes_tolerate_common_small_model_formats():
    text = "R01 - price\n**R02**: Convenience\n[R03] theme: health\nsure! R04 is variety"
    assert parse_model_codes(text, {"R01", "R02", "R03", "R04"}) == {
        "R01": "price", "R02": "convenience", "R03": "health"}
