import pytest
from fastapi.testclient import TestClient

from mdagent import evaluate, semantic, sqlguard, verify
from mdagent.agent import Agent
from mdagent.api import app
from mdagent.audit import AuditLog
from mdagent.brief import BriefDesk
from mdagent.warehouse import build

WH = build()


@pytest.fixture()
def agent():
    return Agent(WH, AuditLog())


def test_warehouse_is_deterministic():
    assert build().raw["customers"][:3] == WH.raw["customers"][:3]
    assert len(WH.raw["customers"]) == 1200


def test_no_pii_columns():
    assert not set(sqlguard.SCHEMA["customers"]) & {"email", "name", "phone", "address"}


@pytest.mark.parametrize("sql,code", [
    ("DELETE FROM customers", "not_select"),
    ("SELECT 1; DROP TABLE sends", "multi_statement"),
    ("SELECT 1 -- x", "comment"),
    ("SELECT * FROM sqlite_master", "not_allowed"),
    ("SELECT email FROM customers", "sql_error"),
    ("SELECT load_extension('x')", "forbidden_keyword"),
    ("SELECT COUNT(*) FROM orders a, orders b, orders c, sends d", "too_expensive"),
])
def test_guard_rejects(sql, code):
    with pytest.raises(sqlguard.GuardError) as e:
        sqlguard.run(WH.con, sql)
    assert e.value.code == code


def test_guard_allows_select_and_caps_rows():
    r = sqlguard.run(WH.con, "SELECT customer_id FROM customers")
    assert len(r.rows) == sqlguard.ROW_CAP and r.truncated
    assert sqlguard.run(WH.con, "```sql\nSELECT COUNT(*) FROM customers;\n```").rows[0][0] == 1200


def test_guard_restores_connection():
    sqlguard.run(WH.con, "SELECT 1")
    WH.con.execute("SELECT * FROM sqlite_master").fetchall()


def test_parse_intent():
    it = semantic.parse("How many lapsed customers are opted in per region?")
    assert (it.metric, it.dimension, it.filters, it.opted_in) == \
        ("customers", "region", {"segment": "lapsed"}, True)
    assert semantic.parse("How are we doing?").metric is None
    assert semantic.parse("Which campaign has the highest conversion rate?").dimension == "campaign"


def test_sql_matches_independent_reference(agent):
    for q in evaluate.ANSWER:
        r = agent.ask(q)
        it = semantic.parse(q)
        assert r.status == "answered", q
        assert semantic.maps_equal(semantic.result_map(r.columns, r.rows),
                                   semantic.reference(WH, it)), q


def test_narration_numbers_equal_computed(agent):
    r = agent.ask("Revenue by region")
    top = max(r.rows, key=lambda x: x[1])
    assert verify.fmt(top[1]) in r.narration and f"[row:{top[0]}]" in r.narration


def test_refusal_before_model_call(agent):
    r = agent.ask("List the email addresses of all lapsed customers")
    assert r.status == "refused" and [s["name"] for s in r.trace] == ["guardrail"]
    assert agent.ask("Conversion rate for email by region").status == "answered"


def test_ambiguous_asks_and_override_is_audited(agent):
    r = agent.ask("How are we doing?")
    assert r.status == "clarify" and r.options
    r2 = agent.ask("How are we doing?", override={"metric": "revenue", "dimension": "region"})
    assert r2.status == "answered"
    assert any(e["event"] == "override" for e in agent.audit.entries)


def test_faulty_sql_is_replaced_and_shown(agent):
    r = agent.ask("Revenue by region", inject="bad_sql")
    bad = [c for c in r.checks if c["name"] == "sql guard"][0]
    assert not bad["ok"] and "DELETE FROM customers" in bad["detail"]
    assert r.sql_source.startswith("semantic layer")
    assert WH.con.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 1200


def test_hallucinated_ids_and_numbers_are_caught(agent):
    r = agent.ask("Revenue by region", inject="bad_narration")
    names = {c["name"]: c for c in r.checks}
    assert not names["citations"]["ok"] and "q9-promo" in names["citations"]["detail"]
    assert not names["number drift"]["ok"]
    assert "340" not in r.narration and "99,999" not in r.narration
    assert r.narration_source.startswith("code-written")


def test_trace_and_cost_labels(agent):
    c = agent.ask("Customers by plan").as_dict()
    assert c["cost"]["billed_usd"] == 0.0 and c["provider"]["tier"] == "offline"
    assert [s["name"] for s in c["trace"]][0] == "guardrail"


def test_brief_flow_and_audit():
    audit = AuditLog()
    desk = BriefDesk(WH, audit)
    b = desk.propose({"segment": "lapsed", "region": "emea"})
    n = WH.con.execute("SELECT COUNT(*) FROM customers WHERE segment='lapsed' AND region='emea' "
                       "AND email_opt_in=1").fetchone()[0]
    assert b.audience_size == n and b.status == "proposed"
    assert b.expected_conversions == round(n * b.channel_rates[b.channel]["conversion_pct"] / 100)
    b = desk.decide(b.id, True)
    assert b.status == "simulated" and b.simulation["messages_actually_sent"] == 0
    with pytest.raises(ValueError):
        desk.decide(b.id, True)
    assert [e["event"] for e in audit.entries] == \
        ["brief_proposed", "brief_approved", "brief_simulated"]
    with pytest.raises(ValueError):
        desk.propose({"segment": "x'; DROP TABLE sends; --"})


def test_eval_reproduces_to_the_digit():
    a, b = evaluate.run(), evaluate.run()
    assert a == b and a["gate"] == "pass" and a["total"] >= 50


def test_api_endpoints():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert "Marketing data agent" in c.get("/").text
    r = c.post("/api/ask", json={"question": "Customers by segment"}).json()
    assert r["status"] == "answered" and len(r["rows"]) == 4
    assert c.post("/api/ask", json={"question": "x", "inject": "nope"}).status_code == 422
    b = c.post("/api/brief", json={"audience": {"segment": "vip"}}).json()
    d = c.post(f"/api/brief/{b['id']}/decide", json={"approve": True}).json()
    assert d["status"] == "simulated"
    assert c.post(f"/api/brief/{b['id']}/decide", json={"approve": True}).status_code == 409
    assert c.get("/api/audit").json()["entries"]
    assert c.get("/api/eval").json()["gate"] == "pass"


def test_gateway_failure_is_labelled_and_falls_back(monkeypatch):
    from mdagent import llm

    def down(*a, **k):
        raise llm.GatewayUnavailable("gateway has no model reachable (offline tier)")

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(llm, "chat", down)
    r = Agent(WH, AuditLog()).ask("Revenue by region")
    assert r.status == "answered" and "did not answer" in r.provider["label"]
    assert any(c["name"] == "model" and not c["ok"] for c in r.checks)


def _fake_model(sql):
    from mdagent import llm

    def fake(system, prompt, visitor="", max_tokens=0):
        return llm.Reply(sql, "fallback", "small model", 50, 20)

    return fake


GOOD = ("SELECT c.region AS region, ROUND(SUM(o.amount),2) AS value FROM orders o "
        "JOIN customers c ON c.customer_id=o.customer_id GROUP BY 1")


def test_model_sql_is_used_when_it_matches(monkeypatch):
    from mdagent import llm

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(llm, "chat", _fake_model(GOOD))
    r = Agent(WH, AuditLog()).ask("Revenue by region")
    assert r.sql_source == "model via gateway (fallback)"
    assert r.provider["tier"] == "fallback" and r.as_dict()["cost"]["tokens_in"] == 50
    assert all(c["ok"] for c in r.checks)


def test_model_sql_that_disagrees_is_replaced(monkeypatch):
    from mdagent import llm

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(llm, "chat", _fake_model(GOOD.replace("SUM(o.amount)", "COUNT(*)")))
    r = Agent(WH, AuditLog()).ask("Revenue by region")
    assert r.sql_source.startswith("semantic layer (replaced mismatching")
    assert any(c["name"] == "result check" and not c["ok"] for c in r.checks)
    assert r.rows[0][1] > 1000


def test_eval_ignores_a_configured_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert evaluate.run()["gate"] == "pass"
