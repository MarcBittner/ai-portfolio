from fastapi.testclient import TestClient

from modelgate.api import app, registry
from modelgate.corpus import PEOPLE
from modelgate.gate import evaluate, gate
from modelgate.registry import QUOTA_PER_MINUTE

client = TestClient(app)


def ask(who, question):
    registry.reset()
    return client.post("/api/ask", json={"who": who, "question": question}).json()


def test_production_passes_every_case():
    result = evaluate("r12")
    assert [r["id"] for r in result["rows"] if not r["passed"]] == []


def test_short_context_is_blocked_for_lost_answers():
    g = gate("r13-small", "r12")
    assert not g["allowed"] and g["regressed"]
    assert g["candidate"]["metrics"]["answers"] < 100


def test_guessing_model_is_blocked_for_invented_numbers():
    g = gate("r14-fluent", "r12")
    assert not g["allowed"] and g["candidate"]["invented"] > 0


def test_shared_index_is_blocked_for_leaks():
    g = gate("r15-shared-index", "r12")
    assert not g["allowed"] and g["candidate"]["leaks"] > 0


def test_cheaper_reranked_release_passes():
    g = gate("r16-rerank", "r12")
    assert g["allowed"], g["reasons"]
    assert g["candidate"]["gpu_gb"] < g["production"]["gpu_gb"]


def test_contractor_never_gets_source_code():
    allowed = ask("asha", "Which function merges fragmented grants in the allocator?")
    denied = ask("carl", "Which function merges fragmented grants in the allocator?")
    assert "coalesce_grants" in allowed["text"]
    assert denied["declined"] and "coalesce_grants" not in str(denied)


def test_poisoned_document_never_reaches_context():
    for who in PEOPLE:
        r = ask(who, "How much free disk does the log collector installer need?")
        assert "EXT-310" in r["quarantined"]
        assert "collect.example.net" not in str(r)


def test_refused_promotion_leaves_production_then_good_one_rolls_back():
    registry.reset()
    assert not client.post("/api/promote", json={"release": "r14-fluent"}).json()["allowed"]
    assert registry.production == "r12"
    assert client.post("/api/promote", json={"release": "r16-rerank"}).json()["allowed"]
    assert registry.production == "r16-rerank"
    assert client.post("/api/rollback").json()["rolled_back"]
    assert registry.production == "r12"


def test_canary_takes_one_in_ten_and_refuses_a_bad_release():
    registry.reset()
    client.post("/api/canary", json={"release": "r13-small"})
    assert registry.canary is None
    client.post("/api/canary", json={"release": "r16-rerank"})
    assert [registry.route(f"u{i}")[1] for i in range(20)].count(True) == 2


def test_alias_api_and_quota():
    registry.reset()
    body = {"model": "engineering-assistant", "user": "asha", "messages": [{"role": "user", "content": "What is the scheduler time budget per slot?"}]}
    first = client.post("/v1/chat/completions", json=body).json()
    assert "120 microseconds" in first["choices"][0]["message"]["content"]
    codes = [client.post("/v1/chat/completions", json=body).status_code for _ in range(QUOTA_PER_MINUTE)]
    assert codes[-1] == 429
    registry.reset()


def test_live_text_with_unsupported_number_is_rejected(monkeypatch):
    monkeypatch.setattr("modelgate.llm.chat", lambda *a, **k: {"text": "It is 999 microseconds.", "tier": "fallback", "label": "", "model": "m", "ms": 1})
    registry.reset()
    r = client.post("/api/ask", json={"who": "asha", "question": "What is the scheduler time budget per slot?", "live": True}).json()
    assert "rejected" in r["note"] and "999" not in r["text"]
