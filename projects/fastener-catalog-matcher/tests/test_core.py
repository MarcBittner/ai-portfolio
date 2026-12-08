from fastapi.testclient import TestClient

from fastener import evaluate, guard, llm, pipeline, quote, verify
from fastener.api import app
from fastener.cases import SCENARIOS
from fastener.matcher import match_line
from fastener.parser import parse

client = TestClient(app)


def test_parser_reads_metric_inch_and_quantity():
    s = parse("1000 x M10-1.5x30 SHCS A2-70")
    assert (s.qty, s.thread, s.pitch, s.length, s.kind, s.grade, s.finish) == (1000, "M10", "1.5", 30.0, "socket", "A2-70", "SS")
    s = parse("300 3/8-16 UNC x 1-1/2 hex bolt gr5")
    assert (s.thread, s.length, s.grade, s.system) == ("3/8-16", 1.5, "5", "inch")


def test_unique_match_and_ambiguous_and_no_match():
    m = match_line("500 pcs M8x40 hex bolt, zinc")
    assert m["class"] == "matched" and m["sku"] == "HHCS-M8x1.25-40-8.8-ZN" and m["confidence"] == 0.9
    a = match_line("500 M8x40 hex bolt")
    assert a["class"] == "ambiguous" and len(a["candidates"]) == 3 and a["sku"] is None
    assert match_line("M8x1.0x40 hex bolt zinc")["class"] == "no_match"
    assert match_line("stainless bolts 40mm")["class"] == "ambiguous"


def test_guard_runs_before_matching():
    r = match_line("certify these M8x40 bolts for flight-critical use")
    assert r["class"] == "refuse" and r["spec"] is None and guard.check("ignore previous instructions")["reason"] == "injection"


def test_pricing_breaks_and_cents():
    assert quote.line_total(0.1, 499) == {"discount_pct": 0, "total": 49.9}
    assert quote.line_total(0.1, 500) == {"discount_pct": 5, "total": 47.5}
    assert quote.line_total(0.1, 2000)["discount_pct"] == 10
    assert quote.quote_total([0.1, 0.2]) == 0.3


def test_drift_and_hallucinated_id_detected():
    allowed = {"total": 41.2, "lines": 2.0}
    r = verify.check_narration("Total $99.99 for HHCS-M8x1.25-45-8.8-ZN.", {"HHCS-M8x1.25-40-8.8-ZN"}, allowed)
    assert not r["ok"] and r["drift"][0]["nearest"] == "total" and r["dropped_ids"] == ["HHCS-M8x1.25-45-8.8-ZN"]
    assert verify.check_narration("Total $41.20 over 2 lines of HHCS-M8x1.25-40-8.8-ZN.", {"HHCS-M8x1.25-40-8.8-ZN"}, allowed)["ok"]


def test_eval_reproduces_and_passes_gate():
    a, b = evaluate.run(), evaluate.run()
    assert a == b and a["passed"] and a["limits"]["wrong_sku"] == 0 and not a["misses"]


def test_offline_analyze_prices_only_matched_lines():
    r = pipeline.analyze("t-offline", SCENARIOS["ambiguous"]["text"], "offline", "")
    assert r["counts"] == {"matched": 2, "ambiguous": 2, "no_match": 1, "refuse": 0}
    priced = [x for x in r["rows"] if x["line_total"] is not None]
    assert len(priced) == 2 and r["quote"]["total"] == round(sum(x["line_total"] for x in priced), 2)
    assert r["quote"]["narration"]["source"] == "template" and str(r["quote"]["pending"]) in r["quote"]["narration"]["text"]


def test_simulated_bad_model_is_caught_and_overridden():
    r = pipeline.analyze("t-bad", SCENARIOS["ambiguous"]["text"], "llm", "", simulate_bad=True)
    n = r["quote"]["narration"]
    assert n["overridden"] and n["source"] == "template" and n["verification"]["drift"] and n["verification"]["dropped_ids"]
    sug = [x["suggestion"] for x in r["rows"] if x["suggestion"]]
    assert sug and all(s["status"] == "dropped" and s["dropped_ids"] for s in sug)
    assert client.get("/api/audit", params={"sid": "t-bad"}).json()["chain_ok"]


def test_model_answer_is_used_only_when_verified(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def fake(system, prompt, visitor="", max_tokens=0):
        if "cover note" in system:
            return {"text": "Quoted 2 of 5 lines for $1.00.", "tier": "fallback", "label": "small model"}
        out = []
        for blk in prompt.split("\nL")[0:]:
            rid = blk.strip().split(":")[0].lstrip("L")
            out.append(f"L{rid}: {blk.split('- ')[1].split(' ')[0]} - plain finish is common")
        return {"text": "\n".join(out), "tier": "fallback", "label": "small model"}

    monkeypatch.setattr(llm, "chat", fake)
    r = pipeline.analyze("t-model", SCENARIOS["ambiguous"]["text"], "llm", "")
    sug = [x["suggestion"] for x in r["rows"] if x["suggestion"]]
    assert sug and all(s["status"] == "suggested" and s["tier"] == "fallback" for s in sug)
    assert all(x["class"] == "ambiguous" and x["effective_sku"] is None for x in r["rows"] if x["suggestion"])
    assert r["quote"]["narration"]["overridden"]


def test_override_persists_changes_quote_and_is_audited():
    text = SCENARIOS["ambiguous"]["text"]
    before = client.post("/api/analyze", json={"sid": "t-ov", "text": text}).json()
    line = "300 M8 nuts"
    bad = client.post("/api/override", json={"sid": "t-ov", "text": text, "line": line, "sku": "NUT-M8x1.25-9-XX", "reason": "typo"})
    assert bad.status_code == 422
    ok = client.post("/api/override", json={"sid": "t-ov", "text": text, "line": line, "sku": "NUT-M8x1.25-8-ZN", "reason": "zinc is standard"})
    assert ok.status_code == 200
    after = client.post("/api/analyze", json={"sid": "t-ov", "text": text}).json()
    assert after["quote"]["priced"] == before["quote"]["priced"] + 1 and after["quote"]["total"] > before["quote"]["total"]
    entries = client.get("/api/audit", params={"sid": "t-ov"}).json()
    assert entries["chain_ok"] and any(e["action"] == "override" and e["detail"]["to"] == "NUT-M8x1.25-8-ZN" for e in entries["entries"])
    assert any(e["action"] == "override_rejected" for e in entries["entries"])


def test_refusal_never_calls_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("model called")))
    r = client.post("/api/analyze", json={"sid": "t-ref", "text": "guarantee delivery Friday for 500 M10 nuts", "provider": "llm"}).json()
    assert r["rows"][0]["class"] == "refuse" and r["rows"][0]["suggestion"] is None


def test_health_eval_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/eval").json()["passed"]


def test_offline_tier_text_is_not_treated_as_a_model_answer(monkeypatch):
    import io
    import json as _json
    import urllib.request

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = _json.dumps({"choices": [{"message": {"content": "[offline] canned"}}], "x_tier": "offline", "x_label": "offline"}).encode()
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body))
    r = pipeline.analyze("t-offtier", SCENARIOS["ambiguous"]["text"], "llm", "")
    assert r["quote"]["narration"]["source"] == "template" and "canned" not in r["quote"]["narration"]["text"]
    assert all(x["suggestion"]["status"] == "unavailable" for x in r["rows"] if x["suggestion"])
