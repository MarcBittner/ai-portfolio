from pocketsuite_demo.engine import Engine


def test_seed_matches_the_spec_sample(client, eng):
    mara = lambda t: eng.row(f"SELECT COUNT(*) n FROM {t} WHERE merchant_id=1")["n"]  # noqa: E731
    assert mara("clients") == 30
    assert mara("appointments") == 60
    assert mara("payments") == 12
    assert eng.row("SELECT COUNT(*) n FROM payments WHERE merchant_id=1 AND status='disputed'")["n"] == 2
    assert eng.row("SELECT COUNT(*) n FROM deliveries WHERE outcome='duplicate_ignored'")["n"] >= 1
    assert eng.row("SELECT COUNT(*) n FROM merchants")["n"] == 3
    assert eng.trial_balance()["balanced"]


def test_health_and_reset(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["payments"] == 23
    client.post("/api/chaos/duplicate")
    assert client.get("/health").json()["payments"] == 20
    client.post("/api/reset")
    assert client.get("/health").json()["payments"] == 23


def test_empty_engine_has_nothing_to_show():
    e = Engine(seeded=False)
    assert e.row("SELECT COUNT(*) n FROM payments")["n"] == 0
    assert e.balances()["clearing"] == 0


def test_ui_has_the_three_screens(client):
    html = client.get("/").text
    for screen in ("booking", "webhooks", "risk"):
        assert f'data-screen="{screen}"' in html


def test_seed_has_a_held_and_a_released_pro(client):
    decisions = {m: client.get(f"/api/merchants/{m}/risk").json() for m in (1, 2, 3)}
    assert decisions[1]["decision"] == "hold" and decisions[2]["decision"] == "hold"
    assert decisions[3]["decision"] == "release" and decisions[3]["available_cents"] > 0
    paid = client.post("/api/merchants/3/payout").json()["payout"]
    assert paid["status"] == "released" and paid["amount_cents"] == decisions[3]["available_cents"]
