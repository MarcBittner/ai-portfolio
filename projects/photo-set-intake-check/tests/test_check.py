from datetime import date, timedelta

from fastapi.testclient import TestClient

from photocheck import data
from photocheck.api import app, server_today

client = TestClient(app)


def send(sample: str, **over):
    today = server_today()
    photos = next(s for s in data.samples(today) if s["id"] == sample)["photos"]
    photos = [{**p, "taken_on": p["taken_on"] and p["taken_on"].isoformat()} for p in photos]
    return client.post("/api/check", json={"consent": True, "adult": True, "today": today.isoformat(), "photos": photos, **over})


def test_full_set_is_ready_and_paid():
    r = send("complete").json()
    assert (r["ready"], r["accepted"], r["pay_cents"]) == (True, 8, 400)
    assert send("complete", bonus=True).json()["pay_cents"] == 560


def test_poor_photos_are_rejected_with_a_reason_and_pay_nothing():
    r = send("poor").json()
    why = {p["name"]: " ".join(p["why"]) for p in r["photos"] if not p["accepted"]}
    assert "dark" in why["recent-12.jpg"] and "Blurred" in why["recent-13.jpg"]
    assert "already" in why["pose-15.jpg"] and "10 years" in why["history-17.jpg"]
    assert "Too small" in why["history-18.jpg"] and "No date" in why["history-18.jpg"]
    assert not r["ready"] and r["pay_cents"] == 0


def test_older_selfies_need_a_year_between_them_and_duplicates_do_not_count():
    r = send("one-season").json()
    assert not r["ready"] and any("one year apart" in t for t in r["todo"])
    assert r["photos"][-1]["why"] == ["Looks the same as recent-21.jpg."]


def test_nothing_is_checked_without_consent_and_no_image_is_accepted():
    assert send("complete", consent=False).status_code == 403
    assert send("complete", adult=False).status_code == 403
    assert send("complete", image="data:image/jpeg;base64,AAAA").status_code == 422
    assert send("complete", today=(date.today() - timedelta(days=40)).isoformat()).status_code == 422
