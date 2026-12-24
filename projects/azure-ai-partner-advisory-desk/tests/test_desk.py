from fastapi.testclient import TestClient

from advisorydesk import ai, assess, cost, notes
from advisorydesk.api import app
from advisorydesk.cases import CASES

client = TestClient(app)
BY_ID = {c["id"]: {k: v for k, v in c.items() if k != "id"} for c in CASES}


def test_unchecked_posting_goes_to_a_specialist():
    r = client.post("/api/assess", json={"case": BY_ID["journals"]}).json()
    assert r["verdict"] == assess.SPECIALIST
    assert "finance controls specialist" in r["handover"]


def test_recommended_design_is_the_cheapest_that_fits():
    for c in BY_ID.values():
        opts = cost.options(c)
        best = cost.recommend(opts)
        assert best["fits"]
        assert best["monthly"] == min(o["monthly"] for o in opts if o["fits"])
        assert best["monthly"] == round(sum(x["usd"] for x in best["lines"]), 2)
    assert cost.recommend(cost.options(BY_ID["invoices"]))["name"] == cost.DOCS


def test_more_small_model_and_licensed_users_lower_cost():
    c = BY_ID["manuals"]
    assert cost.options(c, small_share=0.9)[1]["monthly"] < cost.options(c, small_share=0.1)[1]["monthly"]
    assert cost.options({**c, "m365_share": 100})[0]["monthly"] == 0


def test_edited_price_changes_the_figure_and_bad_price_is_refused():
    c = BY_ID["invoices"]
    assert cost.options(c, {"pages_usd": 20})[2]["monthly"] - cost.options(c)[2]["monthly"] == 40
    assert client.post("/api/assess", json={"case": c, "prices": {"nope": 1}}).status_code == 422


def test_invented_number_and_wrong_citation_are_rejected():
    out = ai.explain("owner", "Verdict: Feasible\n$250", "Feasible", "fallback",
                     chat=lambda *a: ("Feasible, about $99 a month.", "m"))
    assert out["text"] == "fallback" and "99" in out["checked"]
    found = notes.search("How do we secure Azure AI services?")
    assert found[0]["title"] == "Securing Azure AI services"
    bad = ai.answer("q", found, chat=lambda *a: ("Use keys [99].", "m"))
    assert not bad["model"]
    good = ai.answer("q", found, chat=lambda *a: (f"Use Entra ID [{found[0]['id']}].", "m"))
    assert good["model"]


def test_unknown_topic_is_not_answered():
    r = client.post("/api/ask", json={"question": "Can we move a mainframe to quantum computers?"}).json()
    assert r["notes"] == [] and "specialist" in r["text"]


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "partner advisory desk" in client.get("/").text
