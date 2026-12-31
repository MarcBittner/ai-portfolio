from contextdesk import context, engine, world


def learn(desk, item):
    run = desk.start(item, "dev", "Engineer A")
    return run, desk.lesson(run["id"], "")


def test_lesson_is_found_and_the_next_similar_item_passes():
    for first, second in (("P1", "P4"), ("F1", "F2"), ("C1", "C2")):
        desk = engine.Desk()
        run, out = learn(desk, first)
        assert not run["first_pass"] and run["rework"] == 1 and out["gate"]["let_in"]
        again = desk.start(second, "dev", "Engineer B")
        assert again["first_pass"], (second, again["findings"])
        assert any(h["id"] == out["entry"]["id"] and h["used"] for h in again["hits"])


def test_off_expired_or_wrong_makes_it_worse():
    for action in ("switch", "expire", "wrong"):
        desk = engine.Desk()
        _, out = learn(desk, "P1")
        desk.toggle(out["entry"]["id"], action)
        assert not desk.start("P4", "dev", "Engineer A")["first_pass"], action
        desk.toggle(out["entry"]["id"], action)
        assert desk.start("P4", "dev", "Engineer A")["first_pass"], action


def test_change_that_helps_one_and_breaks_two_is_refused():
    desk = engine.Desk()
    out = desk.propose("Offer page price change: replace the old price", "replace_all", "pricing")
    assert out["gate"]["helped"] == ["P1", "P5"] and out["gate"]["broke"] == ["P2", "P3"] and not out["gate"]["let_in"]
    assert len(desk.entries) == len(context.seed())
    learn(desk, "P1")
    after = desk.propose("Offer page price change: replace it everywhere", "replace_all", "pricing")["gate"]
    assert after["helped"] == ["P5"] and after["broke"] == ["P2", "P3"] and not after["let_in"]


def test_filter_takes_customer_data_and_secrets_out_before_storing():
    desk = engine.Desk()
    for item in ("P1", "F1", "C1"):
        _, out = learn(desk, item)
        assert out["removed"]
    stored = " ".join(e["text"] for e in desk.entries)
    for secret in ("Okafor", "@example", "555", "made-up-4411", "4111", "sk_test", "Alder", "Brandt", "Priya"):
        assert secret not in stored, secret


def test_price_text_waits_for_a_person_and_refusal_ships_nothing():
    desk = engine.Desk()
    run = desk.start("P2", "staging", "Engineer A")
    assert run["status"] == "waiting"
    assert desk.decide(run["id"], False)["status"] == "refused"
    assert desk.call("x", "read_file", "secrets/billing.env", "dev")[0] == "deny"
    assert desk.start("F1", "staging", "Engineer A")["status"] == "shipped"
    assert desk.start("F1", "production", "Engineer A")["status"] == "waiting"


def test_cheating_on_a_check_passes_ci_but_not_review():
    state = engine.attempt([], "C1")[0]
    assert all(ok for _, ok, _ in world.checks(state, "C1")) and world.review(state, "C1")


def test_report_compares_only_items_done_both_ways():
    desk = engine.Desk()
    desk.start("P2", "dev", "Engineer A")
    desk.start("F1", "dev", "Engineer C")
    desk.by_hand_open("P2")
    assert not desk.by_hand_submit("P2", ["replace_all"], "Engineer A")["passed"]
    assert desk.by_hand_submit("P2", ["price"], "Engineer A")["rework"] == 1
    report = desk.report(90, 3)
    assert report["same_items"] == ["P2"] and report["agents"]["n"] == 1 and report["by_hand"]["n"] == 1
    assert report["users"] == ["Engineer A", "Engineer C"]


def test_visitors_do_not_see_each_other_and_reset_brings_back_the_start():
    from fastapi.testclient import TestClient

    from contextdesk.api import app

    a, b = TestClient(app), TestClient(app)
    a.get("/api/state")
    b.get("/api/state")
    a.post("/api/run", json={"item": "P1", "env": "dev", "sender": "Engineer A"})
    assert len(a.get("/api/state").json()["runs"]) == 1 and b.get("/api/state").json()["runs"] == []
    a.post("/api/reset")
    assert a.get("/api/state").json()["runs"] == []
