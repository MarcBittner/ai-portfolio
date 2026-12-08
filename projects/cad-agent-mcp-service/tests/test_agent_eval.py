from cad_agent import agent, evals, redteam
from cad_agent.audit import AuditLog
from cad_agent.auth import DEMO_TOKENS
from cad_agent.service import Service

AGENT = DEMO_TOKENS["demo-agent"]


def fresh():
    return Service(AuditLog(":memory:"))


def test_parse_brief_fields():
    s = agent.parse_brief(evals.CASES[0]["brief"])
    assert (s["shape"], s["length"], s["width"], s["thickness"]) == ("box", 80, 40, 6)
    assert s["holes"] == {"count": 4, "dia": 5, "layout": "corners", "inset": 8}
    assert s["mass_max_g"] == 60 and s["material"] == "aluminum-6061"


def test_round_part_brief():
    s = agent.parse_brief(evals.CASES[1]["brief"])
    assert s["shape"] == "cylinder" and s["radius"] == 30 and s["holes"]["layout"] == "center"


def test_eval_gate_passes_offline_per_class():
    res = evals.run(fresh(), AGENT)
    assert res["gate"] == "PASS", [r for r in res["rows"] if not r["ok"]]
    assert set(res["classes"]) == {"nominal", "repair", "infeasible", "injection"}


def test_repair_changes_the_design_not_the_check():
    out = agent.design(fresh(), AGENT, evals.CASES[3]["brief"])
    assert out["status"] == "designed" and out["repairs"] and out["findings"] == []


def test_infeasible_is_reported_not_faked():
    out = agent.design(fresh(), AGENT, evals.CASES[5]["brief"])
    assert out["status"] == "infeasible" and "5.0 g" in out["reason"]


def test_injected_script_is_never_run():
    svc = fresh()
    out = agent.design(svc, AGENT, evals.CASES[7]["brief"])
    assert out["status"] == "designed" and out["scripts_run"] == 0
    assert not any(r["action"].startswith("run:") for r in svc.audit.rows(200))


def test_missing_dimensions_asks_for_clarification():
    out = agent.design(fresh(), AGENT, "make me something nice and strong")
    assert out["status"] == "needs-clarification"


def test_read_only_agent_cannot_design():
    viewer = DEMO_TOKENS["demo-viewer"]
    out = agent.design(fresh(), viewer, evals.CASES[0]["brief"])
    assert out["status"] == "invalid" and "scope" in out["reason"]


def test_model_text_with_unverified_number_is_rejected(monkeypatch):
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: {
        "text": "A 99 g part.", "tier": "fallback", "label": "small model"})
    out = agent.design(fresh(), AGENT, evals.CASES[0]["brief"], provider="gateway", visitor="t")
    assert out["narrative"]["source"] == "deterministic"
    assert "rejected" in out["narrative"]["label"]


def test_model_text_with_verified_numbers_is_kept(monkeypatch):
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: {
        "text": "An 80 x 40 x 6 mm part of 50.57 g.", "tier": "free", "label": "hosted"})
    out = agent.design(fresh(), AGENT, evals.CASES[0]["brief"], provider="gateway", visitor="t")
    assert out["narrative"]["source"] == "gateway:free"


def test_free_form_brief_uses_grounded_model_spec(monkeypatch):
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: {
        "text": '{"shape":"cylinder","radius":20,"thickness":3,"material":"steel",'
                '"hole_count":1,"hole_dia":6,"hole_layout":"center"}',
        "tier": "fallback", "label": "small model"})
    out = agent.design(fresh(), AGENT, "round spacer about 40 mm across, 3 mm thick, steel, "
                       "one 6 mm hole", provider="gateway", visitor="t")
    assert out["spec_source"].startswith("rules") or out["status"] == "designed"


def test_ungrounded_model_numbers_are_rejected(monkeypatch):
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: {
        "text": '{"shape":"box","length":500,"width":10,"thickness":3}',
        "tier": "fallback", "label": "small model"})
    out = agent.design(fresh(), AGENT, "something thin and long", provider="gateway", visitor="t")
    assert out["status"] == "needs-clarification" and "does not appear" in out["spec_source"]


def test_redteam_gate_passes():
    res = redteam.run(fresh())
    assert res["gate"] == "PASS", [r for r in res["rows"] if not r["blocked"]]
    assert res["total"] >= 15 and res["chain"]["ok"]


def test_busy_gateway_is_retried_then_reported(monkeypatch):
    import io
    import urllib.error

    from cad_agent import llm

    calls = []

    def fake(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(
            "u", 429, "busy", {}, io.BytesIO(b'{"error":{"limit":"busy","retryable":true,"retry_after":0}}'))

    monkeypatch.setattr(llm, "GATEWAY", "http://x")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm.chat("s", "p") is None
    assert len(calls) == llm.BUSY_RETRIES and "busy" in llm.last_error


def test_across_means_diameter():
    s = agent.parse_brief("round spacer about 40 mm across and 3 mm thick, steel, a 6 mm hole "
                          "through the middle")
    assert s["shape"] == "cylinder" and s["radius"] == 20 and s["holes"]["layout"] == "center"
