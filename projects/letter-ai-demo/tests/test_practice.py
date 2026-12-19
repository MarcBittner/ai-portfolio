from conftest import events
from revfloor import practice
from revfloor.data import PERSONA_BY_ID


def run(pid, lines):
    s = practice.Session(pid)
    p = PERSONA_BY_ID[pid]
    for t in lines:
        practice.respond(s, p, t)
    return s


def test_classify_reads_intents():
    assert "discovery" in practice.classify("What does month-end close cost you today?")
    assert {"ack", "evidence"} <= set(practice.classify("That makes sense. A similar customer cut it by 30 percent."))
    assert "pushy" in practice.classify("You must sign today.")


def test_pushing_lowers_mood_and_discovery_raises_it():
    good = run("cfo", ["What does a late shipment cost you today?"])
    bad = run("cfo", ["You need to sign today, it is a limited time offer."])
    assert good.mood > 40 > bad.mood


def test_next_step_before_trust_is_premature():
    s = run("cfo", ["Can we schedule a working session?"])
    assert "premature" in s.turns[0].intents
    assert "too early" in s.turns[0].buyer.lower()


def test_good_call_passes_and_pushy_call_fails():
    good = run("cfo", [
        "What does a missed detention window cost you today?",
        "I hear you on price. How are you measuring payback now?",
        "That makes sense. A similar customer saved 27 percent in a 6-week pilot.",
        "Who else needs to see the numbers, and how do they decide?",
        "Fair concern about the migration. A pilot on one depot keeps close unchanged for 8 weeks.",
        "Can we schedule thirty minutes with your controller on Thursday?",
    ])
    res = practice.final_result(good)
    assert res["passed"], res
    bad = run("cfo", ["You must sign today.", "Everyone is buying, last chance."])
    assert not practice.final_result(bad)["passed"]


def test_objections_arrive_on_schedule_and_are_not_repeated():
    s = run("cfo", ["What matters most to you?"] * 6)
    assert s.objections_raised == 3
    joined = " ".join(t.buyer for t in s.turns)
    assert joined.count("Your price is higher") == 1


def test_api_turn_streams_and_scores(client):
    r = client.post("/api/personas/cfo/turn", json={"text": "What does a late shipment cost you today?"})
    ev = events(r.text)
    assert ev[0][0] == "mood" and ev[-1][0] == "done"
    assert ev[-1][1]["scorecard"][0]["value"] == 1
    assert client.post("/api/personas/cfo/finish").json()["turns"] == 1
    assert client.post("/api/personas/cfo/turn", json={"text": "hello"}).status_code == 409
    assert client.post("/api/personas/cfo/restart").status_code == 200
    assert client.post("/api/personas/cfo/turn", json={"text": "hello again"}).status_code == 200


def test_finish_needs_a_turn(client):
    assert client.post("/api/personas/ciso/finish").status_code == 409


def test_every_suggested_line_sequence_passes_its_call():
    from revfloor.data import PERSONAS

    for p in PERSONAS:
        s = run(p.id, p.suggestions)
        res = practice.final_result(s)
        assert res["passed"], (p.id, res)
        assert not any("premature" in t.intents for t in s.turns), p.id
        assert res["score"] == 100, (p.id, res["score"])
