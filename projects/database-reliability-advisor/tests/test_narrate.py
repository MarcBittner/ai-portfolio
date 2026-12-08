import pytest

from dbra import agent, narrate
from gw import make_gateway


@pytest.fixture
def inv():
    return agent.investigate("missing-index", 0)


def use(monkeypatch, srv):
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")


def test_no_gateway_gives_labelled_deterministic_text(inv):
    n = narrate.narrate(inv)
    assert n["source"] == "deterministic" and "[c1]" in n["text"]


def test_valid_model_draft_is_kept_and_labelled(inv, monkeypatch):
    ratio = inv["cells"][0]["ratio"]
    use(monkeypatch, make_gateway(f"p95 is {ratio} times worse [c1]; one new query is to blame "
                                  "[c4]."))
    n = narrate.narrate(inv)
    assert n["source"] == "model" and "small CPU model" in n["label"]


def test_draft_citing_missing_cell_is_rejected(inv, monkeypatch):
    use(monkeypatch, make_gateway("It is the index [c99]."))
    n = narrate.narrate(inv)
    assert n["source"] == "rejected" and n["text"] == n["deterministic"]


def test_draft_with_invented_number_is_rejected(inv, monkeypatch):
    use(monkeypatch, make_gateway("Latency rose 87 percent [c1]."))
    assert narrate.narrate(inv)["source"] == "rejected"


def test_offline_tier_is_not_presented_as_a_model(inv, monkeypatch):
    use(monkeypatch, make_gateway("canned", tier="offline"))
    assert narrate.narrate(inv)["source"] == "deterministic"


def test_index_advice_without_a_model_uses_plan_analysis():
    r = narrate.advise_index("q-orders-history")
    assert r["source"] == "deterministic"
    assert r["columns"] == ["customer_id", "status", "created_at"]


def test_good_model_index_is_accepted_after_plan_analysis(monkeypatch):
    use(monkeypatch, make_gateway('{"columns": ["customer_id", "status", "created_at"]}'))
    r = narrate.advise_index("q-orders-history")
    assert r["source"] == "model" and r["gain"] > 10_000


def test_useless_model_index_is_rejected(monkeypatch):
    use(monkeypatch, make_gateway('{"columns": ["merchant_id"]}'))
    r = narrate.advise_index("q-orders-history")
    assert r["source"] == "rejected" and "only" in r["label"]
    assert r["columns"] == ["customer_id", "status", "created_at"]


def test_hallucinated_column_and_prose_are_rejected(monkeypatch):
    use(monkeypatch, make_gateway('{"columns": ["customer_uuid"]}'))
    assert narrate.advise_index("q-orders-history")["source"] == "rejected"
    use(monkeypatch, make_gateway("Add an index on customer_id."))
    assert narrate.advise_index("q-orders-history")["source"] == "rejected"


def test_index_that_already_exists_is_rejected(monkeypatch):
    use(monkeypatch, make_gateway('{"columns": ["created_at"]}'))
    assert narrate.advise_index("q-orders-history")["source"] == "rejected"
