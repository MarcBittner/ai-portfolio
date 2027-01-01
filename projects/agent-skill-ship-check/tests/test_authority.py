"""Rights only shrink, and a token is good for one agent, one chain and one hour."""

import jwt
import pytest

from skillship import authority as au

KEY = b"test-key-" * 4
ALL = set(au.RIGHTS)
HELD = {"release-lead": ALL, "billing-dev": {"files:read", "files:write", "tests:run"}, "support-dev": {"files:read"}}


@pytest.fixture
def guard():
    return au.Guard(KEY, HELD)


def delegated(guard, person, allowed, agent="fixer", scope=None, now=0):
    request = guard.person_token(person, allowed, "r1", now)
    return guard.exchange(request, guard.actor_token(agent, now), scope, now)


def check(guard, token, right, agent="fixer", now=10, signer=None):
    proof = au.proof(guard.secret(signer or agent), token, right, "parcel/units.py")
    return guard.check(token, proof, right, "parcel/units.py", now)


def test_token_names_the_person_and_nests_the_chain(guard):
    parent = delegated(guard, "billing-dev", ALL)
    child = guard.exchange(parent, guard.actor_token("doc-writer", 0), None, 0)
    claims = jwt.decode(child, KEY, algorithms=["HS256"], options={"verify_exp": False})
    assert claims["sub"] == "billing-dev"
    assert claims["act"] == {"sub": "doc-writer", "act": {"sub": "fixer"}}


def test_agent_never_has_more_than_the_person(guard):
    token = delegated(guard, "billing-dev", ALL)
    assert check(guard, token, "files:write").ok
    refused = check(guard, token, "branch:push")
    assert not refused.ok and refused.code == "missing_right" and "does not hold" in refused.limit


def test_sub_agent_never_has_more_than_its_parent(guard):
    parent = delegated(guard, "release-lead", ALL, "planner", {"files:read"})
    with pytest.raises(au.Denied) as denied:
        guard.exchange(parent, guard.actor_token("test-runner", 0), {"files:read", "files:write"}, 0)
    assert denied.value.body["error"] == "invalid_scope"
    child = guard.exchange(parent, guard.actor_token("test-runner", 0), None, 0)
    refused = check(guard, child, "files:write", "test-runner")
    assert refused.code == "missing_right" and "planner did not pass" in refused.limit


def test_only_the_registered_starter_can_start_a_sub_agent(guard):
    parent = delegated(guard, "release-lead", ALL, "builder")
    with pytest.raises(au.Denied):
        guard.exchange(parent, guard.actor_token("test-runner", 0), None, 0)


def test_right_taken_from_the_person_stops_a_token_already_issued():
    held = {**HELD}
    guard = au.Guard(KEY, held)
    token = delegated(guard, "billing-dev", ALL)
    assert check(guard, token, "files:write").ok
    held["billing-dev"] = {"files:read"}
    assert check(guard, token, "files:write").code == "missing_right"


def test_token_copied_to_another_agent_is_refused(guard):
    token = delegated(guard, "billing-dev", ALL)
    refused = check(guard, token, "files:read", signer="builder")
    assert refused.code == "wrong_agent"


def test_ended_token_is_refused(guard):
    token = delegated(guard, "billing-dev", ALL)
    assert check(guard, token, "files:read", now=au.AGENT_TTL - 1).ok
    assert check(guard, token, "files:read", now=au.AGENT_TTL).code == "token_ended"


def test_chain_with_a_link_cut_out_is_refused(guard):
    parent = delegated(guard, "billing-dev", ALL)
    child = guard.exchange(parent, guard.actor_token("doc-writer", 0), None, 0)
    claims = jwt.decode(child, KEY, algorithms=["HS256"], options={"verify_exp": False})
    claims["act"] = {"sub": "doc-writer"}
    unsigned_by_us = jwt.encode(claims, "another-key-" * 3, algorithm="HS256")
    assert check(guard, unsigned_by_us, "files:read", "doc-writer").code == "bad_token"
    # Even with a good signature the chain has to match who may start whom.
    resigned = jwt.encode(claims, KEY, algorithm="HS256")
    assert check(guard, resigned, "files:read", "doc-writer").code == "bad_chain"


def test_refusal_says_what_was_missing_who_may_give_it_and_the_call(guard):
    token = delegated(guard, "billing-dev", {"files:read"})
    body = check(guard, token, "files:write").refusal
    assert body["missing"] == "files:write"
    assert body["who_can_give"] == "billing-dev"
    assert body["next_call"]["path"] == "/api/asks"
    assert body["next_call"]["body"] == {"token": "$token", "right": "files:write"}
