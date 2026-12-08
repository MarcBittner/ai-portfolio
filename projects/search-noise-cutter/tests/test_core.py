import pytest

from noisecut import answer as ans
from noisecut import evaluate, gateway
from noisecut.corpus import BY_ID, PAGES, TOPICS
from noisecut.engine import Engine, jaccard, plan, search, spam_score

Q = {t.id: t.query for t in TOPICS}


@pytest.fixture(scope="module")
def eng():
    return Engine()


def test_baseline_is_noisy_agent_is_clean(eng):
    for t in TOPICS:
        base = eng.baseline(t.query)
        assert sum(p.kind != "original" for p in base) >= 3
        res = search(eng, t.query)
        assert res["kept"] == 4
        assert all(BY_ID[r["id"]].kind == "original" for r in res["results"])


def test_every_drop_has_a_reason_and_right_class(eng):
    expect = {"spam": "spam", "syndicated": "duplicate", "stale": "stale"}
    for t in TOPICS:
        for d in search(eng, t.query)["dropped"]:
            assert d["reason"]
            k = BY_ID[d["id"]].kind
            assert expect.get(k, "offtopic") == d["kind"], d


def test_duplicate_names_the_earlier_copy(eng):
    d = next(x for x in search(eng, Q["power-bank"])["dropped"] if x["id"] == "pb-5")
    assert "flightnotes.example" in d["reason"]


def test_listicle_title_is_not_spam(eng):
    for pid in ("pb-4", "sd-4", "hp-4"):
        doc = next(d for d in eng.docs if d.p.id == pid)
        assert spam_score(doc)[0] < 0.6


def test_off_corpus_abstains(eng):
    r = search(eng, "how do I renew a passport")
    assert r["status"] == "abstained" and r["results"] == [] and r["found"] == 0
    assert ans.answer("x", [], "offline")["claims"] == []


def test_jaccard_bounds():
    assert jaccard({1, 2}, {1, 2}) == 1.0 and jaccard(set(), {1}) == 0.0


def test_planner_rules_and_model_validation(monkeypatch):
    r = plan("can I fly with a lithium power bank", "offline")
    assert r["queries"][0].startswith("can I fly") and r["source"] == "rules"
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {
        "text": '{"queries":["airline rules for power banks","x"]}', "tier": "fallback", "label": "L"})
    m = plan("can I fly with a lithium power bank", "gateway")
    assert m["source"] == "model" and "airline rules for power banks" in m["queries"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "x", "tier": "fallback", "label": "L"})
    assert plan("can I fly with a lithium power bank", "gateway")["source"] == "rules"
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {
        "text": "Can I travel with a lithium battery in my bag? Fly with power bank?",
        "tier": "fallback", "label": "L"})
    p = plan("can I fly with a lithium power bank", "gateway")
    assert p["source"] == "model" and "Fly with power bank" in p["queries"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: None)
    assert "unreachable" in plan("can I fly with a lithium power bank", "gateway")["provider"]["label"]


def test_every_extractive_claim_is_valid(eng):
    for t in TOPICS:
        res = search(eng, t.query)
        a = ans.answer(t.query, res["results"], "offline")
        assert a["claims"] and all(ans.claim_is_valid(c) for c in a["claims"])


def test_model_claims_with_invented_quote_are_dropped(eng, monkeypatch):
    res = search(eng, Q["power-bank"])
    top = res["results"][0]
    real = BY_ID[top["id"]].body[:40]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {
        "text": '{"claims":[{"passage":1,"quote":"Power banks are banned everywhere","answer":"no"},'
                f'{{"passage":{top["n"]},"quote":"{real}","answer":"ok"}}]}}',
        "tier": "fallback", "label": "L"})
    a = ans.answer(Q["power-bank"], res["results"], "gateway")
    assert len(a["claims"]) == 1 and a["claims"][0]["quote"] == real
    assert a["provider"]["tier"] == "fallback"
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {
        "text": '{"claims":[{"passage":1,"quote":"made up","answer":"x"}]}', "tier": "fallback", "label": "L"})
    b = ans.answer(Q["power-bank"], res["results"], "gateway")
    assert b["provider"]["tier"] == "fallback" and "not found" in b["provider"]["label"]
    assert all(ans.claim_is_valid(c) for c in b["claims"])


def test_eval_gate_passes_and_is_deterministic(eng):
    a, b = evaluate.run(eng), evaluate.run(eng)
    assert a["passed"] and a["digest"] == b["digest"]
    assert a["summary"]["baseline"]["noise_at_5"] > 0.5 and a["summary"]["agent"]["noise_at_5"] == 0


def test_corpus_shape():
    assert len(PAGES) == 42 and len({p.id for p in PAGES}) == 42


def test_gateway_retries_when_busy_then_labels_it(monkeypatch):
    import io
    import urllib.error

    calls = []

    def busy(req, timeout=0):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(
            b'{"error":{"limit":"busy","retryable":true,"retry_after":0}}'))
    monkeypatch.setattr(gateway.urllib.request, "urlopen", busy)
    r = gateway.chat("s", "p", 10)
    assert len(calls) == 3 and r["tier"] == "busy" and "busy" in r["label"]


def test_truncated_model_reply_keeps_complete_claims():
    cut = ('{"claims":[{"passage":1,"quote":"a b","answer":"x"},{"passage":2,"quote":"c d","answer":"y"},'
           '{"passage":3,"quote":"e')
    got = ans.complete_claims(cut)
    assert [c["passage"] for c in got] == [1, 2]
    assert ans.complete_claims("no json") == []
