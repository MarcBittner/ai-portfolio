import json

from fastapi.testclient import TestClient

from signoffdesk import contract, cost, policy, rebaseline, retrieve
from signoffdesk.api import app
from signoffdesk.lambda_handler import lambda_handler

client = TestClient(app)
KEY = {"X-Api-Key": contract.DEMO_KEY}


def post(body, headers=KEY, path="/v1/retrieve"):
    contract._hits.clear()
    return client.post(path, content=body if isinstance(body, str) else json.dumps(body), headers=headers)


def ids(who, query="refund on a service plan cancel", **extra):
    r = post({"query": query, "caller_id": who, "top_k": 10, **extra})
    assert r.status_code == 200
    return [x["citation"]["document_id"] for x in r.json()["results"]]


def test_each_caller_sees_only_their_groups_in_every_mode():
    for mode in ("keyword", "vector", "hybrid"):
        for who, user in retrieve.USERS.items():
            for doc_id in ids(who, "refund credit investigation battery retention visit price", mode=mode):
                doc = next(d for d in retrieve.CORPUS["documents"] if d["id"] == doc_id)
                assert set(doc["allowed_groups"]) & set(user["groups"]), (who, doc_id, mode)
    assert "SV-301" in ids("supervisor") and "SV-301" not in ids("phone-agent")
    assert ids("contractor") == []


def test_replaced_document_is_left_out_unless_asked():
    assert "KB-102" in ids("phone-agent") and "KB-101" not in ids("phone-agent")
    assert "KB-101" in ids("phone-agent", include_superseded=True)


def test_a_question_the_content_does_not_answer_is_not_grounded():
    r = post({"query": "What is the weather on Mars?", "caller_id": "supervisor"}).json()
    assert r["grounded"] is False and r["results"] == []
    assert "SV-301" in ids("supervisor", "Can the customer get a refund on a service plan?")


def test_citation_points_at_the_quoted_text():
    for x in post({"query": "goodwill credit", "caller_id": "billing"}).json()["results"]:
        c = x["citation"]
        body = next(d["body"] for d in retrieve.CORPUS["documents"] if d["id"] == c["document_id"])
        assert body[c["char_start"] : c["char_end"]] == x["text"]


def test_errors_share_one_shape_and_name_the_field():
    good = {"query": "refund", "caller_id": "billing"}
    cases = [
        (post(good, headers={}), 401, "X-Api-Key"),
        (post({**good, "groups": ["supervisors"]}), 422, "groups"),
        (post({**good, "top_k": True}), 422, "top_k"),
        (post({**good, "caller_id": []}), 422, "caller_id"),
        (post('{"query": '), 400, "body"),
        (post("[" * 3000), 400, "body"),
        (post(good, path="/v2/retrieve"), 404, "version"),
    ]
    for r, status, field in cases:
        assert r.status_code == status
        assert r.json()["error"]["field"] == field
        assert set(r.json()) == {"request_id", "api_version", "error"}


def test_rate_limit_and_recovery():
    contract._hits.clear()
    body = json.dumps({"query": "gas", "caller_id": "billing"})
    codes = [contract.handle(KEY, body, client="c", now=100.0)[0] for _ in range(contract.LIMIT + 1)]
    assert codes[-2:] == [200, 429]
    assert contract.handle(KEY, body, client="c", now=100.0 + contract.WINDOW)[0] == 200


def test_lambda_gives_the_same_answer_as_the_web_service():
    contract._hits.clear()
    body = {"query": "error code E47", "caller_id": "phone-agent"}
    out = lambda_handler({"headers": {"x-api-key": contract.DEMO_KEY}, "body": json.dumps(body)})
    assert out["statusCode"] == 200
    assert json.loads(out["body"])["results"] == post(body).json()["results"]
    assert json.loads(out["body"])["results"][0]["citation"]["document_id"] == "KB-111"


def test_cost_arithmetic():
    r = cost.estimate({
        "documents": 1000, "tokens_per_document": 1000, "chunk_tokens": 200, "overlap_tokens": 100,
        "changed_percent_per_month": 10, "queries_per_month": 1_000_000, "query_tokens": 10, "min_ocu": 1,
        "ocu_hour_usd": 1, "embed_usd_per_million_tokens": 1, "api_lambda_usd_per_million_requests": 5,
        "reembeds_per_year": 12,
    })
    assert r["chunks"] == 10000 and r["first_ingest_usd"] == 2
    assert list(r["monthly_usd"].values()) == [730, 0.2, 10, 5, 2]
    assert r["monthly_total_usd"] == 747.2
    bad = client.post("/api/cost", json={**cost.DEFAULTS, "overlap_tokens": 300})
    assert bad.status_code == 422


def test_rebaseline_flags_growth_missing_groups_and_missing_sources():
    out = {r["source"]: r["verdict"] for r in rebaseline.check(rebaseline.EXAMPLE)}
    assert out["Teams channel files"] == "change control"
    assert out["Support Knowledge site"] == "within design"
    assert all(r["verdict"] == "change control" for r in rebaseline.check([]))


def test_loose_policy_goes_back_and_starting_policies_pass():
    loose = policy.review(json.dumps(policy.SAMPLE))
    assert loose["verdict"] == "send back"
    assert {f["statement"] for f in loose["findings"]} == {"Everything", "Files", "Pass"}
    for name in policy.COMPONENTS:
        assert policy.review(json.dumps(policy.least_privilege(name)))["findings"] == []
    for junk in ("", "[]", '{"Statement": [1]}', "[" * 5000):
        assert client.post("/api/policy", json={"text": junk}).status_code == 422
