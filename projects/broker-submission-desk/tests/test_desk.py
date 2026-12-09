import io

from fastapi.testclient import TestClient

from submission_desk import appetite, data, evaluate, extract, llm, quotes
from submission_desk.api import app

BAKERY = data.SUBMISSIONS["bakery"]["text"]


def rows(text, model=None):
    return {r["field"]: r for r in extract.merge(extract.rules_extract(text), model or {})}


def test_guided_samples_match_gold():
    for key, gold in data.GOLD.items():
        got = rows(data.SUBMISSIONS[key]["text"])
        for field, r in got.items():
            value = "CONFLICT" if r["status"] == "conflict" else r["value"]
            assert value == gold.get(field), (key, field)


def test_model_claims_need_a_real_supporting_quote():
    reply = ("revenue | 9,000,000 | ANNUAL GROSS SALES: $3,850,000\n"
             "employees | 40 | we employ forty\n"
             "state | WA | STATE: WA\n")
    ok, rejected = extract.parse_model(reply, BAKERY)
    assert list(ok) == ["state"]
    assert {r["field"] for r in rejected} == {"revenue", "employees"}


def test_model_only_value_goes_to_review():
    ok, _ = extract.parse_model("revenue | 4,500,000 | about four and a half million in sales", data.HOLDOUT["machine"][0])
    assert rows(data.HOLDOUT["machine"][0], ok)["revenue"]["status"] == "review"


def test_export_blocks_until_conflict_is_resolved():
    fields = list(rows(BAKERY).values())
    assert not extract.export(fields, {})["ok"]
    done = extract.export(fields, {"revenue": "$3,850,000"})
    assert done["ok"] and done["record"]["revenue"] == 3_850_000


def test_cheapest_quote_is_not_recommended():
    c = quotes.compare()
    assert c["cheapest"] == "Cedar Specialty" and c["recommended"] == "Northgate Mutual"
    assert quotes.check_note(quotes.template_note(c), c) is None
    assert quotes.check_note("We recommend Northgate Mutual at $12,000.", c)
    assert quotes.check_note("We recommend Cedar Specialty, not Northgate Mutual.", c)


def test_appetite_rules():
    top = appetite.search("commercial roofing contractor", "TX", 6_800_000, 3)
    assert [r["carrier"] for r in top if r["verdict"] == "in appetite"] == ["Cedar Specialty", "Atlas Surplus Lines"]
    assert appetite.search("veterinary clinic", "OR")[0]["verdict"] == "needs info"


def test_eval_gate_and_api():
    assert evaluate.evaluate()["passed"]
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    out = client.post("/api/extract", json={"text": BAKERY}).json()
    assert out["model_answered"] is False and "offline" in out["model"]
    assert client.post("/api/export", json={"fields": out["fields"], "decisions": {"revenue": "3850000"}}).json()["ok"]


def test_right_values_with_bad_model_quotes_are_kept_on_the_documents_evidence():
    reply = """insured_name | Harbor Lane Bakery LLC | From: Dana (producer)
state | WA | From: Dana (producer)
revenue | $3,850,000 | From: Dana (producer)
employees | 38 | From: Harbor Lane Bakery LLC
occurrence_limit | $1M per occurrence | From: Harbor Lane Bakery LLC
aggregate_limit | $2M aggregate | From: Harbor Lane Bakery LLC
effective_date | 01/15/2027 | From: Harbor Lane Bakery LLC
loss_count | 1 | From: Harbor Lane Bakery LLC
loss_incurred | $12,500 | From: Harbor Lane Bakery LLC"""
    ok, rejected = extract.parse_model(reply, BAKERY)
    assert not rejected and len(ok) == 9
    assert all(c["quote_by"] == "code" and c["quote"] in BAKERY for cs in ok.values() for c in cs)
    assert rows(BAKERY, ok)["revenue"]["status"] == "conflict"
    assert extract.parse_model("employees | 83 | From: Harbor Lane Bakery LLC", BAKERY)[1]


def test_client_outwaits_a_slow_first_answer(monkeypatch):
    body = b'{"x_tier":"fallback","x_label":"small","choices":[{"message":{"content":"hi"}}]}'

    def slow(req, timeout):
        if timeout < 170:
            raise TimeoutError
        return io.BytesIO(body)

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    monkeypatch.delenv("LLM_TIMEOUT", raising=False)
    monkeypatch.setattr(llm.urllib.request, "urlopen", slow)
    assert llm.chat("s", "p").text == "hi"
