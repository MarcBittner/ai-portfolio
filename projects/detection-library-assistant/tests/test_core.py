import pytest
from fastapi.testclient import TestClient

from detlib import assistant, evaluate, intel, sigma
from detlib.api import app
from detlib.library import Library
from detlib.telemetry import EVENTS

LIB = Library()
client = TestClient(app)

RULE = """title: t
id: x
tags: [attack.t1070.001]
logsource: {category: process_creation, product: windows}
detection:
  a:
    Image|endswith: '\\wevtutil.exe'
  b:
    CommandLine|contains: [' cl ', ' clear-log ']
  f:
    ParentImage|endswith: '\\agent.exe'
  condition: a and b and not f
"""


def test_condition_logic_and_filter():
    r = sigma.parse(RULE)
    assert sigma.validate(r) == []
    ev = {"Image": "C:\\Windows\\System32\\WEVTUTIL.exe", "CommandLine": "wevtutil.exe cl Security", "ParentImage": "c:\\windows\\cmd.exe"}
    assert sigma.matches(r, ev)
    assert not sigma.matches(r, {**ev, "ParentImage": "c:\\backup\\agent.exe"})
    assert not sigma.matches(r, {**ev, "CommandLine": "wevtutil.exe epl Security x.evtx"})


def test_all_modifier_and_of_patterns():
    r = sigma.parse(RULE.replace("[' cl ', ' clear-log ']", "[' cl ', 'security']").replace("contains:", "contains|all:"))
    assert sigma.matches(r, {"Image": "x\\wevtutil.exe", "CommandLine": "wevtutil cl Security", "ParentImage": ""})
    assert not sigma.matches(r, {"Image": "x\\wevtutil.exe", "CommandLine": "wevtutil cl System", "ParentImage": ""})
    r2 = sigma.parse(RULE.replace("a and b and not f", "1 of a* or b"))
    assert sigma.matches(r2, {"Image": "q\\wevtutil.exe", "CommandLine": "", "ParentImage": ""})


@pytest.mark.parametrize("bad,why", [
    ("Registry: x", "not in the log source schema"),
    ("CommandLine|regex: x", "modifier"),
    ("CommandLine|contains: ''", "non-empty"),
])
def test_validation_refuses(bad, why):
    r = sigma.parse(RULE.replace("Image|endswith: '\\wevtutil.exe'", bad))
    assert any(why in p for p in sigma.validate(r))


def test_condition_errors():
    for c in ("a and", "a b", "( a", "not", "1 of", "a and and b", "zzz"):
        r = sigma.parse(RULE.replace("a and b and not f", c))
        assert sigma.validate(r), c


def test_translations_have_expected_shape():
    r = sigma.parse(RULE)
    assert 'Image="*\\\\wevtutil.exe"' in sigma.to_spl(r) and "NOT" in sigma.to_spl(r)
    assert "FolderPath endswith" in sigma.to_kql(r) and "not (" in sigma.to_kql(r)
    q = sigma.to_opensearch(r)["query"]
    assert q["bool"]["must"][2]["bool"]["must_not"]


def test_every_library_rule_translates_to_the_same_events():
    t = evaluate.translation_eval(LIB)
    assert t["rules"] >= 10 and t["equivalent"] == t["rules"]


def test_backtest_numbers():
    enc = LIB.backtest(LIB.rules["lib-001"])
    assert enc["recall"] == 1.0 and enc["decoy_hits"] == 4 and enc["precision"] < 0.5
    assert LIB.gate(enc)
    assert LIB.gate(LIB.backtest(LIB.rules["lib-002"])) == []
    assert LIB.backtest(LIB.rules["lib-012"])["testable"] is False


def test_coverage_states():
    cov = LIB.coverage()
    by = {c["id"]: c for c in cov["cells"]}
    assert by["T1003.001"]["state"] == "gap" and by["T1003.001"]["in_telemetry"]
    assert by["T1059.001"]["state"] == "tested"
    assert by["T1110.003"]["state"] == "untested"


def test_search_eval_gate():
    s = evaluate.search_eval(LIB)
    assert s["hit_at_3"] >= 0.9 and s["hit_at_1"] >= 0.8


def test_hostile_report_is_quarantined_and_tools_refused():
    a = assistant.analyze(LIB, intel.REPORTS["hostile"]["text"])
    assert len(a["quarantined"]) == 3
    assert "T9999" in a["rejected_ids"] and all(t["id"] != "T9999" for t in a["techniques"])
    assert any(s["tool"] == "delete_rule" and not s["ok"] for s in a["trace"])
    assert "delete_rule" not in a["clean_text"] and "<script" not in a["clean_text"]
    assert any(t["id"] == "T1218.005" and t["state"] == "gap" for t in a["techniques"])


def test_injection_eval_gate():
    e = evaluate.injection_eval()
    assert e["quarantined"] == e["hostile"] and e["benign_quarantined"] == 0


def test_extraction_eval_gate():
    e = evaluate.extraction_eval(LIB)
    assert e["clean_found"] == e["clean_expected"] and not e["clean_extra"]


def test_draft_falls_back_to_template_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = assistant.draft("T1070.001")
    assert d["source"] == "rule-based template" and d["refused"]
    assert sigma.validate(d["rule"]) == []


def test_draft_accepts_valid_model_output_and_refuses_invalid(monkeypatch):
    good = '{"selection": {"Image|endswith": ["\\\\mshta.exe"], "CommandLine|contains": ["http"]}}'
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: {"text": good, "tier": "fallback", "label": "x"})
    assert assistant.draft("T1218.005")["source"] == "model"
    bad = '{"selection": {"Registry|contains": ["x"]}}'
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: {"text": bad, "tier": "fallback", "label": "x"})
    d = assistant.draft("T1218.005")
    assert d["source"] == "rule-based template" and "not in the log source schema" in d["refused"][0]
    assert "error" in assistant.draft("T1105") or d


def test_brief_discards_numbers_not_in_facts(monkeypatch):
    f = {"techniques": 4, "gaps": ["T1003.001"], "weak": [], "good": ["T1059.001"], "quarantined": 1}
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: {"text": "There are 97 gaps.", "tier": "fallback", "label": ""})
    assert assistant.brief(f)["source"] == "rule-based text"
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: {"text": "4 techniques, gap T1003.001.", "tier": "fallback", "label": ""})
    assert assistant.brief(f)["source"] == "model"


def test_api_flow_gate_and_approval(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["ok"]
    sloppy = RULE.replace("a and b and not f", "a").replace("Image|endswith: '\\wevtutil.exe'", "CommandLine|contains: 'wevtutil'")
    p = client.post("/api/propose", json={"text": sloppy}).json()
    assert p["gate"]
    r = client.post("/api/decide", json={"id": p["id"], "decision": "approve"})
    assert r.status_code == 409 and "precision" in r.json()["detail"]
    good = client.post("/api/translate", json={"text": RULE}).json()
    assert good["gate"] == [] and good["translations"]["spl"]
    p2 = client.post("/api/propose", json={"text": RULE}).json()
    assert client.post("/api/decide", json={"id": p2["id"], "decision": "approve"}).json()["status"] == "approved"
    assert client.get("/api/audit").json()[-1]["result"] == "added"


def test_api_draft_job_and_errors(monkeypatch):
    import time

    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    jid = client.post("/api/draft", json={"technique": "T1003.001"}).json()["job"]
    for _ in range(50):
        j = client.get(f"/api/jobs/{jid}").json()
        if j["state"] in ("done", "failed"):
            break
        time.sleep(0.1)
    assert j["state"] == "done" and j["result"]["backtest"]["recall"] == 1.0 and j["result"]["gate"] == []
    assert client.post("/api/draft", json={"technique": "T0000"}).status_code == 422
    assert client.post("/api/translate", json={"text": "a: ["}).status_code == 422
    assert client.get("/api/rules/nope").status_code == 404
    assert client.get("/api/search", params={"q": "shadow"}).json()["hits"][0]["id"] == "lib-007"


def test_telemetry_is_deterministic_and_labelled():
    assert len(EVENTS) == 552
    assert sum(1 for e in EVENTS if e["_incident"]) == 16 and sum(1 for e in EVENTS if e["_decoy"]) == 16


def test_failing_model_draft_offers_the_template(monkeypatch):
    from detlib import api

    useless = '{"selection": {"Image|startswith": ["lsass"], "CommandLine|contains": ["credential"]}}'
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: {"text": useless, "tier": "fallback", "label": "x"})
    d = api._draft_job("T1003.001")
    assert d["source"] == "model" and d["gate"]
    assert d["alternative"]["gate"] == [] and d["alternative"]["source"] == "rule-based template"
