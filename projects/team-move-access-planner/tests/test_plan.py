from teammove import data
from teammove import plan as rules


def plan(visitor, person, **params):
    answer = visitor.get("/api/plan", params={"person": person, **params})
    assert answer.status_code == 200, answer.text
    return answer.json()


def rights(lines):
    return {line["right_key"] for line in lines}


def test_the_three_lists_for_a_move_into_treasury(visitor):
    p = plan(visitor, "dana")
    assert rights(p["give"]) == {"mail:treasury", "accounting:cash", "payments:release"}
    assert rights(p["take"]) == {"mail:ap", "tickets:invoices", "accounting:bills", "payments:enter"}
    assert rights(p["ask"]) == {"accounting:export"}


def test_every_line_says_why(visitor):
    p = plan(visitor, "dana")
    why = {line["right_key"]: line["why"] for line in p["take"] + p["give"] + p["ask"]}
    assert "Accounts payable" in why["tickets:invoices"]
    assert "Treasury" in why["accounting:cash"]
    assert "by hand by Lee Varga on 2 Mar 2026" in why["accounting:export"]


def test_the_forbidden_pair_is_split_before_the_new_right_arrives(visitor):
    p = plan(visitor, "dana")
    enter = next(line for line in p["take"] if line["right_key"] == "payments:enter")
    assert enter["when"] == "Mon 4 Jan, before the new right is given"
    assert "enter a payment and release it" in enter["rule"]
    other = next(line for line in p["take"] if line["right_key"] == "mail:ap")
    assert other["when"] == "on Tue 19 Jan"
    assert "rule" not in other or other["rule"] is None


def test_a_hand_given_right_that_breaks_the_pair_cannot_be_kept(visitor):
    p = plan(visitor, "jonas")
    question = p["ask"][0]
    assert question["right_key"] == "payments:release"
    assert question["keep_blocked"] and "release" in question["keep_blocked"]
    refused = visitor.post(
        "/api/do", json={"person": "jonas", "step": "monday", "decisions": {"payments:release": "keep"}}
    )
    assert refused.status_code == 409
    assert "enter a payment and release it" in refused.json()["detail"]


def test_license_money_counts_only_seats_that_change(visitor):
    p = plan(visitor, "dana")
    assert p["money"] == {"added": 0, "freed": 19}
    collections = plan(visitor, "sam", answers="accounting:reports=take")
    assert collections["money"] == {"added": 24, "freed": 45}
    kept = plan(visitor, "sam", answers="accounting:reports=keep")
    assert kept["money"] == {"added": 24, "freed": 0}


def test_bad_input_is_refused(visitor):
    assert visitor.get("/api/plan", params={"person": "nobody"}).status_code == 404
    assert visitor.post("/api/do", json={"person": "dana", "step": "monday"}).status_code == 409
    wrong = {"person": "dana", "step": "monday", "decisions": {"mail:ap": "keep"}}
    assert visitor.post("/api/do", json=wrong).status_code == 422
    long = {"person": "d" * 500, "step": "monday"}
    assert visitor.post("/api/do", json=long).status_code == 422


def test_a_hand_given_right_says_when_it_goes_only_for_the_chosen_answer():
    held = data.starting_rights("dana")

    def when(answers):
        return rules.build("dana", held, answers)["ask"][0]["when"]

    assert when({}).startswith("if you take it away: on ")
    assert when({"accounting:export": "keep"}).startswith("stays, review on ")
    assert when({"accounting:export": "take"}).startswith("on ")
