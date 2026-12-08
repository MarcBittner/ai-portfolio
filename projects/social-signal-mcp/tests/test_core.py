import pytest

from signalmcp import agent, corpus, evalrun, tools
from signalmcp.ingest import Reject, normalise
from signalmcp.planner import plan
from signalmcp.state import STATE
from signalmcp.store import MAX_BATCH, Store


def test_three_payload_shapes_normalise_to_one_schema():
    rows = corpus.history()[:60]
    seen = {p for p, _ in rows}
    assert seen == set(corpus.PLATFORMS)
    for platform, raw in rows:
        post = normalise(platform, raw)
        assert post.id.startswith(platform + ":") and len(post.author) == 10
        assert "user_" not in post.author


@pytest.mark.parametrize("platform,raw,why", [
    ("microblog", {"id": "1", "user": "u", "created_at": "2026-12-07T11:00:00Z"}, "missing"),
    ("video", {"video_id": "1", "caption": "x", "channel": "c", "ts": "bad"}, "timestamp"),
    ("forum", {"post_id": "1", "body": "x", "author": "a", "posted": "01/01/2030 00:00"},
     "future"),
    ("pigeon", {"id": "1"}, "platform"),
    ("microblog", "not an object", "object"),
])
def test_rejects(platform, raw, why):
    with pytest.raises(Reject, match=why):
        normalise(platform, raw)


def test_ingest_is_idempotent_and_burst_counts():
    store = Store()
    rows = corpus.history()
    first = store.ingest_mixed(rows)
    assert first["accepted"] > 300 and first["rejected"] == 0
    again = store.ingest_mixed(rows)
    assert again["accepted"] == 0 and again["duplicate"] == len(rows)


def test_burst_rejects_and_dead_letters():
    store = STATE.store
    res = store.ingest_mixed(corpus.burst())
    assert res["accepted"] == 24 and res["duplicate"] == 2 and res["rejected"] == 4
    assert len(store.dead) == 4
    again = store.ingest_mixed(corpus.burst())
    assert again["accepted"] == 0 and again["duplicate"] == 26


def test_batch_cap():
    with pytest.raises(ValueError, match="cap"):
        Store().ingest("microblog", [{}] * (MAX_BATCH + 1))


def test_spike_detection_needs_baseline_and_volume():
    assert tools.spike_flags([8, 7, 9])[2][0] is False
    flags = tools.spike_flags([8, 7, 9, 8, 7, 9, 40])
    assert flags[-1][0] is True
    assert tools.spike_flags([2, 1, 2, 1, 2, 1, 9])[-1][0] is False


def test_trend_finds_seeded_spike_then_burst_spike():
    store = STATE.store
    quark = tools.topic_trend(store, "Quark Sneakers", 7)
    assert quark.spike_days == ["2026-12-06"] and quark.top_tags[0] == "delivery"
    assert tools.topic_trend(store, "Lumen Bikes", 7).spike_days == []
    store.ingest_mixed(corpus.burst())
    assert tools.topic_trend(store, "Lumen Bikes", 7).spike_days == ["2026-12-07"]


def test_search_is_capped_and_marked_truncated():
    res = tools.search_posts(STATE.store, brand="Quark Sneakers", days=14, limit=10)
    assert res.returned == 10 and res.truncated and res.total_matches > 10
    assert all(len(p.text) <= tools.SNIPPET for p in res.posts)
    with pytest.raises(ValueError):
        tools.search_posts(STATE.store, brand="Nope Inc")


def test_search_query_escapes_like_wildcards():
    assert tools.search_posts(STATE.store, query="%", days=14).total_matches == 0


def test_planner_routes_and_abstains():
    assert plan("What is happening with Lumen Bikes today?").steps[0].tool == "topic_trend"
    assert plan("Compare all brands").steps[0].tool == "compare_brands"
    assert plan("anything about the company?").abstain
    assert plan("What is the weather?").abstain


def test_validator_rejects_invented_figures_and_ids():
    lines, ids = evalrun._FACTS
    assert agent.validate("12 posts [forum:fr1]", lines, ids) is None
    assert "99" in agent.validate("99 posts", lines, ids)
    assert "fr9" in agent.validate("see [forum:fr9]", lines, ids)


def test_eval_gates_pass():
    report = evalrun.run()
    assert report["passed"], report


async def test_ask_through_mcp_offline():
    out = await agent.ask("What is happening with Quark Sneakers over the last 3 days?")
    assert [s["tool"] for s in out["steps"]] == ["topic_trend", "search_posts"]
    assert out["source"] == "template" and "2026-12-06" in out["answer"]
    assert out["evidence"] and all(s["ok"] for s in out["steps"])


async def test_ask_abstains_without_calling_tools():
    out = await agent.ask("What is the weather in Berlin?")
    assert out["source"] == "abstain" and out["steps"] == []


def test_tone_filter():
    res = tools.search_posts(STATE.store, brand="Quark Sneakers", days=14, tone="negative")
    assert res.total_matches > 0 and all(p.sentiment < 0 for p in res.posts)


def test_validator_accepts_reformatted_dates_but_not_new_numbers():
    lines = ["Quark: spike days: 2026-12-06 (40 posts, z 22.6)."]
    assert agent.validate("On December 6, 2026 there were 40 posts.", lines, set()) is None
    assert agent.validate("On December 7 there were 40 posts.", lines, set())
