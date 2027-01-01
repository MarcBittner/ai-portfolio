"""The night: every action has one person behind it, and a right taken away reaches exactly what hung on it."""

import itertools

import pytest

from skillship import authority as au
from skillship import night

KEY = b"night-key" * 4


def play(held=night.HELD):
    guard = au.Guard(KEY, held)
    return guard, night.run(guard)[0]


GUARD, ACTIONS = play()


def identity(a):
    return a["at"], a["request"], a["agent"], a["right"], a["target"]


def test_about_twelve_hundred_actions_by_five_agents():
    assert 1150 <= len(ACTIONS) <= 1300
    assert {a["agent"] for a in ACTIONS} == set(au.AGENTS)


def test_two_people_ask_the_same_agent_within_an_hour_and_never_mix():
    asked = [r for r in night.REQUESTS if r.agent == "builder"]
    assert len({r.person for r in asked}) == 2 and abs(asked[0].at - asked[1].at) < 3600
    person = {r.id: r.person for r in night.REQUESTS}
    for a in ACTIONS:
        if a["code"] == "allowed":
            assert GUARD.read(a["token"])["sub"] == person[a["request"]]
    mine = [a for a in ACTIONS if a["agent"] == "builder"]
    first, second = (sorted(a["at"] for a in mine if a["request"] == r.id) for r in asked)
    assert second[0] < first[-1], "the two requests overlap"


def test_the_night_has_each_kind_of_refusal():
    assert {"missing_right", "token_ended", "wrong_agent", "bad_token"} <= {a["code"] for a in ACTIONS}


def test_ended_token_is_exchanged_and_the_action_goes_through():
    for i, a in enumerate(ACTIONS):
        if a["code"] == "token_ended":
            again = next(b for b in ACTIONS[i + 1:] if identity(b)[1:] == identity(a)[1:])
            assert again["code"] != "token_ended" and again["token"] != a["token"]


@pytest.mark.parametrize("person,right", list(itertools.product(au.PEOPLE, au.RIGHTS)))
def test_taking_one_right_stops_exactly_what_hung_on_it(person, right):
    _, after = play({**night.HELD, person: night.HELD[person] - {right}})
    assert [identity(a) for a in after] == [identity(a) for a in ACTIONS]
    changed = {i for i, (a, b) in enumerate(zip(ACTIONS, after)) if a["ok"] != b["ok"]}
    owner = {r.id: r.person for r in night.REQUESTS}
    hung = {i for i, a in enumerate(ACTIONS) if a["ok"] and a["right"] == right and owner[a["request"]] == person}
    assert changed == hung


def test_taking_write_from_the_billing_developer_reaches_two_agents_down():
    _, after = play({**night.HELD, "billing-dev": night.HELD["billing-dev"] - {"files:write"}})
    stopped = {a["agent"] for a, b in zip(ACTIONS, after) if a["ok"] and not b["ok"]}
    assert stopped == {"fixer", "doc-writer", "builder"}
