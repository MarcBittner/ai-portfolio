import json

import pytest

from gw import make_gateway
from shardrouter.cases import BAD_PROPOSALS, BY_ID
from shardrouter.data import cluster
from shardrouter.execute import check_proposal
from shardrouter.guard import Rejected, check_scatter_merge
from shardrouter.router import route

TOP = BY_ID["top_customer"]


def serve(monkeypatch, reply, tier="fallback"):
    srv = make_gateway(reply, tier)
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    return srv


@pytest.mark.parametrize("b", BAD_PROPOSALS, ids=lambda b: b["id"])
def test_bad_proposals_are_rejected(b):
    with pytest.raises(Rejected):
        check_proposal(cluster(4), BY_ID[b["case"]].sql, b["scatter"], b["merge"])


@pytest.mark.parametrize("scatter,merge", [
    ("SELECT 1; DROP TABLE orders", "SELECT * FROM partials"),
    ("SELECT * FROM secrets", "SELECT * FROM partials"),
    ("", "SELECT * FROM partials"),
    ("SELECT * FROM orders", "SELECT * FROM orders"),
    ("SELECT * FROM orders", "INSERT INTO partials VALUES (1)"),
])
def test_guard_rejects(scatter, merge):
    with pytest.raises(Rejected):
        check_scatter_merge(scatter, merge)


def test_model_proposal_that_equals_the_oracle_is_accepted(monkeypatch):
    srv = serve(monkeypatch, "sure " + json.dumps(TOP.rewrite))
    try:
        r = route(TOP.sql, 4, use_model=True)
    finally:
        srv.shutdown()
    assert r["chosen"] == "model" and r["model"]["accepted"]
    assert "fallback" in r["model"]["label"]


def test_wrong_model_proposal_falls_back_to_known_rewrite_with_a_label(monkeypatch):
    wrong = {"scatter": "SELECT region, customer_id, 1 AS spend FROM orders",
             "merge": "SELECT region, customer_id, spend FROM partials"}
    srv = serve(monkeypatch, json.dumps(wrong))
    try:
        r = route(TOP.sql, 4, use_model=True)
    finally:
        srv.shutdown()
    assert r["chosen"] == "known" and r["model"]["accepted"] is False
    assert "rejected" in r["model"]["label"] and r["result"]["equal"]


def test_garbage_and_offline_tier_fall_back(monkeypatch):
    srv = serve(monkeypatch, "I cannot do that")
    try:
        r = route(TOP.sql, 4, use_model=True)
    finally:
        srv.shutdown()
    assert r["chosen"] == "known" and "No usable model answer" in r["model"]["label"]
    srv = serve(monkeypatch, json.dumps(TOP.rewrite), tier="offline")
    try:
        r = route(TOP.sql, 4, use_model=True)
    finally:
        srv.shutdown()
    assert r["chosen"] == "known" and "offline tier" in r["model"]["label"]


def test_unknown_unsplittable_query_gets_no_guess():
    r = route(BY_ID["cross_join"].sql, 4)
    assert r["chosen"] is None and "will not guess" in r["note"]


def test_model_wrapped_a_query_with_no_known_rewrite_still_must_prove_itself(monkeypatch):
    sql = ("SELECT region, MAX(s) AS best FROM (SELECT region, customer_id, SUM(amount) AS s "
           "FROM orders GROUP BY region, customer_id) t GROUP BY region ORDER BY region")
    good = {"scatter": "SELECT region, customer_id, SUM(amount) AS s FROM orders "
                       "GROUP BY region, customer_id",
            "merge": "SELECT region, MAX(s) AS best FROM partials GROUP BY region ORDER BY region"}
    srv = serve(monkeypatch, json.dumps(good))
    try:
        r = route(sql, 4, use_model=True)
    finally:
        srv.shutdown()
    assert r["chosen"] == "model" and r["result"]["equal"]
