from fastapi.testclient import TestClient

from submission_desk import appetite, data, evaluate, extract, quotes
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
             "employees | 38 | we employ thirty eight\n"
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
