import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection
from django.test import Client

from desk.models import Application, Funding
from desk.seed import reset

DEAL = {"dealer": "Lakeside Marine", "buyer": "Test Buyer", "brand": "Northwake",
        "price_cents": 4_200_000, "down_cents": 600_000, "income_cents": 900_000,
        "debt_cents": 80_000, "score": 740, "term": 120}


def post(path, body=None, key=None):
    headers = {"Idempotency-Key": key} if key else {}
    return Client().post(path, json.dumps(body or {}), content_type="application/json", headers=headers)


def parallel(call, times=8):
    def run(_):
        try:
            return call()
        finally:
            connection.close()

    with ThreadPoolExecutor(times) as pool:
        return list(pool.map(run, range(times)))


def ready_to_fund():
    app = post("/api/applications", DEAL, "ready-to-fund-1").json()
    post(f"/api/applications/{app['id']}/offer", {"program_id": app["offers"][0]["program_id"]})
    for stip in Client().get(f"/api/applications/{app['id']}").json()["stipulations"]:
        post(f"/api/applications/{app['id']}/documents/{stip['id']}")
    return app["id"]


@pytest.fixture(autouse=True)
def sample_data(transactional_db):
    reset()


def test_captive_program_is_offered_first():
    body = post("/api/applications", DEAL, "captive-first-1").json()
    assert body["status"] == "prequalified"
    assert body["offers"][0]["program"] == "Northwake Marine Credit"
    assert "Ridgeline Factory Finance" not in [o["program"] for o in body["offers"]]


def test_concurrent_resends_create_one_application():
    before = Application.objects.count()
    replies = parallel(lambda: post("/api/applications", DEAL, "same-key-0001"))
    assert sorted(r.status_code for r in replies) == [200] * 7 + [201]
    assert len({r.json()["id"] for r in replies}) == 1
    assert Application.objects.count() == before + 1


def test_reusing_a_key_for_another_deal_is_refused():
    post("/api/applications", DEAL, "same-key-0002")
    assert post("/api/applications", {**DEAL, "score": 700}, "same-key-0002").status_code == 409


def test_concurrent_funding_pays_once():
    app_id = ready_to_fund()
    replies = parallel(lambda: post(f"/api/applications/{app_id}/fund"))
    assert [r.status_code for r in replies] == [200] * 8
    assert sum(r.json()["funded_now"] for r in replies) == 1
    assert Funding.objects.filter(application_id=app_id).count() == 1


def test_funding_waits_for_every_document():
    app = post("/api/applications", DEAL, "missing-docs-1").json()
    assert post(f"/api/applications/{app['id']}/fund").status_code == 409
    post(f"/api/applications/{app['id']}/offer", {"program_id": app["offers"][0]["program_id"]})
    reply = post(f"/api/applications/{app['id']}/fund")
    assert reply.status_code == 409 and "Proof of income" in reply.json()["error"]


def test_bad_input_is_refused_in_words():
    reply = post("/api/applications", {**DEAL, "score": 9000}, "bad-input-0001")
    assert reply.status_code == 400 and "Score" in reply.json()["error"]
    assert post("/api/applications", DEAL).status_code == 400


def test_board_filters_by_stage():
    board = Client().get("/api/board?status=funded").json()
    assert {a["status"] for a in board["applications"]} == {"funded"}
    assert board["funded_cents"] > 0


def test_board_query_count_does_not_grow_with_rows(django_assert_num_queries):
    with django_assert_num_queries(3):
        Client().get("/api/board")
