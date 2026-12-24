import time

import pytest
from fastapi.testclient import TestClient

from paidrequests.main import app

api = TestClient(app)


@pytest.fixture
def sample():
    return api.get("/api/sample").json()


def work(v, **kw):
    return {k: v[k] for k in ("tables", "settings", "journal")} | kw


def test_health():
    assert api.get("/health").status_code == 200


def test_sample_numbers_counted_by_hand(sample):
    # 48 lines plus one form that never reached the CRM; nine lost ones worth 2,765.00 plus 864.00 paid twice.
    s = sample["report"]["summary"]
    assert (s["requests"], s["paid_no_project"], s["money_no_project"], s["waiting_for_payment"]) == (49, 9, "3629.00", 4)
    assert s["broken"] == 9 + 5
    c = sample["cause"]
    assert c["conditions"] == ["target language has a region or script code", "form version is 4.12"]
    assert (c["broken_inside"], c["inside"], c["broken_outside"], c["outside"]) == (9, 9, 0, 35)
    assert len(c["next"]) == 2


def test_the_guided_path(sample):
    before = api.post("/api/logins", json=work(sample)).json()
    assert len(before["leaks"]) == 1
    stop = api.post("/api/repair", json=work(sample, project_system="silent_after_save")).json()
    assert stop["stopped"] and stop["open_question"]
    refused = api.post("/api/decide", json=work(stop, request_id="R-4124", choice={"op": "refund"}))
    assert refused.status_code == 409
    done = api.post("/api/repair", json=work(stop)).json()
    assert not done["open_question"]
    refs = [p["external_ref"] for p in done["tables"]["projects"] if p["external_ref"]]
    assert len(refs) - len(set(refs)) == 1  # only the double the payment event had made before
    assert api.post("/api/logins", json=work(done)).json()["leaks"] == []
    assert done["report"]["summary"]["safe"] == 0
    assert done["report"]["summary"]["for_people"] == 6
    assert done["cause"]["found"]  # repairing the records does not repair the form


def test_every_choice_on_offer_can_be_carried_out(sample):
    v = api.post("/api/repair", json=work(sample)).json()
    for _ in range(30):
        offers = [(i["request_id"], b["choices"][0]) for i in v["report"]["items"] for b in i["breaks"] if b["choices"]]
        if not offers:
            break
        rid, c = offers[0]
        r = api.post("/api/decide", json=work(v, request_id=rid, choice=c | ({"date": "2026-12-09 10:00"} if "needs" in c else {})))
        assert r.status_code == 200, r.text
        v = api.post("/api/repair", json=work(r.json())).json()
    # Only the language nobody has mapped is left.
    assert [b["why"].split("line for ")[1][:7] for i in v["report"]["items"] for b in i["breaks"]] == ["zh-Hant"]


def test_two_visitors_do_not_meet(sample):
    api.post("/api/repair", json=work(sample))
    assert api.get("/api/sample").json() == sample


@pytest.mark.parametrize("text,word", [
    ("", "Missing"),
    ("payment_id,deal_id\n1,2", "amount, status, paid_at"),
    ("payment_id,deal_id,amount,status,paid_at\nP,D,ten,succeeded,2026-12-07 09:00", "line 2, amount"),
    ("payment_id,deal_id,amount,status,paid_at\nP,D,1,paid,2026-12-07 09:00", "succeeded, failed, refunded"),
    ("payment_id,deal_id,amount,status,paid_at\nP,D,1,failed,07/12/2026", "is not a time"),
    ("payment_id,deal_id,amount,status,paid_at\nP,D,1,failed,2026-12-07 09:00\nP,D,1,failed,2026-12-07 09:00", "already on line 2"),
])
def test_bad_csv_names_the_line(text, word):
    r = api.post("/api/csv", json={"table": "payments", "text": text})
    assert r.status_code == 422 and word in " ".join(r.json()["errors"])


def test_own_csv_with_other_column_order_and_iso_time():
    text = "\ufeffStatus,payment_id,deal_id,amount,paid_at\nSucceeded,P,D,\"1,200.5\",2026-12-07T09:00:00\n"
    assert api.post("/api/csv", json={"table": "payments", "text": text}).json()["rows"] == [
        {"payment_id": "P", "deal_id": "D", "amount": "1200.50", "status": "succeeded", "paid_at": "2026-12-07 09:00"}]


def test_empty_tables_and_bad_settings(sample):
    r = api.post("/api/check", json={"tables": {}, "settings": {"as_of": "2026-12-07 09:00"}})
    assert r.status_code == 200 and r.json()["report"]["items"] == []
    for bad in ({"as_of": "soon"}, {"project_minutes": 0}, {"language_map": "es-419"}):
        r = api.post("/api/check", json=work(sample, settings=sample["settings"] | bad))
        assert r.status_code == 422 and r.json()["errors"]


def test_a_huge_body_is_refused():
    r = api.post("/api/csv", content=b"x" * 6_000_001, headers={"content-type": "application/json"})
    assert r.status_code == 413


@pytest.mark.parametrize("mode", ["silent_after_save", "silent_before_save"])
def test_after_a_lost_answer_the_page_does_not_pretend_to_know(sample, mode):
    stop = api.post("/api/repair", json=work(sample, project_system=mode)).json()
    i = next(i for i in stop["report"]["items"] if i["request_id"] == "R-4141")
    assert [b["kind"] for b in i["breaks"]] == ["no_answer"]
    assert "P-9002" not in str(i) and stop["report"]["summary"]["paid_no_project"] == 7


def test_a_year_outside_the_calendar_is_refused_in_plain_words(sample):
    for t in ("0001-01-01 00:00", "0999-05-05 10:00"):
        r = api.post("/api/check", json=work(sample, settings=sample["settings"] | {"as_of": t}))
        assert r.status_code == 422 and "is not a time like" in r.json()["errors"][0]
        assert r.json()["errors"][0].startswith("Check as of")


def test_full_size_exports_answer_in_time():
    from world import by_hand, join, lost, settings
    w = join(lost(1))
    for n in range(2, 1500):
        for t, rows in lost(n).items():
            w[t] += rows if t != "accounts" else []
    w["projects"] = [by_hand(n, target_lang="DE" if n % 2 else "ES-LA") for n in range(1, 1500)]
    for path in ("check", "repair", "compare"):
        start = time.monotonic()
        assert api.post(f"/api/{path}", json={"tables": w, "settings": settings().model_dump()}).status_code == 200
        assert time.monotonic() - start < 10
    w["projects"] = []
    start = time.monotonic()
    assert api.post("/api/repair", json={"tables": w, "settings": settings().model_dump()}).status_code == 200
    assert time.monotonic() - start < 10
