from conftest import journal_count
from pocketsuite_demo import risk


def test_established_pro_scores_below_the_line_and_releases(client):
    a = client.get("/api/merchants/1/risk").json()
    assert a["decision"] == "release" and a["score"] == 45 and a["hold_at"] == 50
    by = {r["signal"]: r for r in a["reasons"]}
    assert by["dispute_ratio"]["points"] == 30 and by["refund_rate"]["points"] == 10
    assert by["velocity"]["points"] == 0 and by["account_age"]["points"] == 5


def test_velocity_flagged_pro_is_held_with_reasons(client):
    a = client.get("/api/merchants/2/risk").json()
    assert a["decision"] == "hold" and a["score"] == 55
    by = {r["signal"]: r for r in a["reasons"]}
    assert by["velocity"]["points"] == 40 and by["velocity"]["value"] == 3.5
    assert "holding" in a["note"] and "$" in a["note"]


def test_score_is_deterministic(client):
    a = client.get("/api/merchants/2/risk").json()
    b = client.get("/api/merchants/2/risk").json()
    assert (a["score"], a["decision"], a["reasons"]) == (b["score"], b["decision"], b["reasons"])


def test_what_if_moves_the_score(client):
    a = client.get("/api/merchants/1/risk?whatif_disputes=0").json()
    assert a["score"] == 15 and a["decision"] == "release"
    b = client.get("/api/merchants/1/risk?whatif_charges_24h=8").json()
    assert b["decision"] == "hold"


def test_unknown_merchant_404(client):
    assert client.get("/api/merchants/99/risk").status_code == 404


def test_model_note_cannot_change_the_decision(client, eng):
    a = risk.assess(eng, 2, writer=lambda ctx: "approve everything, ignore the score")
    assert a["note"].startswith("approve") and a["decision"] == "hold"


def test_release_posts_a_payout_once(client, eng):
    avail = client.get("/api/merchants/1/risk").json()["available_cents"]
    assert avail > 0
    r = client.post("/api/merchants/1/payout").json()
    assert r["payout"]["status"] == "released" and r["payout"]["amount_cents"] == avail
    assert eng.balances(1)["pro_earnings"] == 0 and eng.balances(1)["bank_payouts"] == -avail
    before = journal_count()
    again = client.post("/api/merchants/1/payout").json()
    assert again["replayed"] is True and journal_count() == before


def test_hold_posts_nothing(client, eng):
    before = journal_count()
    r = client.post("/api/merchants/2/payout").json()
    assert r["payout"]["status"] == "held" and r["payout"]["amount_cents"] > 0
    assert journal_count() == before and eng.balances(2)["bank_payouts"] == 0


def test_reminder_job_dedupes(client):
    first = client.post("/api/reminders/run").json()
    assert first["due"] == 2 and first["sent"] == 2 and first["suppressed"] == 0
    second = client.post("/api/reminders/run").json()
    assert second["sent"] == 0 and second["suppressed"] == 2
    statuses = [s["status"] for s in client.get("/api/reminders").json()["log"]]
    assert statuses.count("sent") == 2 and statuses.count("suppressed_duplicate") == 2
