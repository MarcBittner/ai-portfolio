import random

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from failovergate import samples
from failovergate.gate import decide
from failovergate.rehearsal import NIL, Net, Old, Refused, Signer, Standby, rehearse, run

NET = Net(chain_id="t", v=140, online=860, missing=0, tip=100)


def rows(bundle):
    return {r["id"]: r for r in rehearse(bundle)["rows"]}


def test_signer_guard():
    s = Signer("a")
    s.sign(5, 0, 2, "X")
    assert s.sign(5, 0, 2, "X").block == "X"  # asked again for the same vote: same answer
    for hrs, block in [((5, 0, 2), NIL), ((5, 0, 1), "X"), ((4, 9, 3), "X")]:
        with pytest.raises(Refused):
            s.sign(*hrs, block)
    s.sign(5, 1, 2, NIL)


def test_both_alive_agree_until_the_validators_turn_to_propose():
    # Six validators in turn, (height + round) % 6 == 0 is this one. Both live from height 103; 108 is its turn.
    r = run(NET, Old(last_height=90, heal=1), Standby(start=0, mark=None, late=False))
    assert r.outcome == "double" and r.conflict[0].height == 108
    assert r.same_heights == [103, 104, 105, 106, 107]


def test_late_proposal_makes_the_new_copy_vote_nil():
    r = run(NET, Old(last_height=90, heal=0), Standby(start=3, mark="skip", late=False))
    assert r.outcome == "double"
    dead = Old(last_height=100, dead_from=0, last_vote=(101, 0, 2, "101-0"))
    assert run(NET, dead, Standby(start=0, mark=None, late=True)).outcome == "double"
    assert run(NET, dead, Standby(start=0, mark="skip", late=True)).outcome == "clean"


def test_halted_chain_by_hand():
    # 650 online + 140 = 790 of 1,000. Without this vote nothing commits.
    net = Net(chain_id="t", v=140, online=650, missing=210, tip=100)
    old = Old(last_height=100, dead_from=0, last_vote=(101, 0, 2, "101-0"))
    assert run(net, old, Standby(start=0, mark="skip", late=False)).outcome == "halted"
    assert run(net, old, Standby(start=0, mark=None, late=True)).outcome == "double"
    good = run(net, old, Standby(start=0, mark=(101, 0, 2, "101-0"), late=True))
    assert good.outcome == "clean" and good.tip > 101


def test_one_block_above_the_tip_is_too_low():
    # The old signer voted for block 101 and died before the chain (at 100) moved on.
    dead = Old(last_height=100, dead_from=0, last_vote=(101, 0, 2, "101-0"))
    assert run(NET, dead, Standby(start=0, mark=(101, 0, 0), late=True)).outcome == "double"
    assert run(NET, dead, Standby(start=0, mark=(102, 0, 0), late=True)).outcome == "clean"


def test_halted_chain_with_the_old_host_still_up():
    b = samples.incident("halted")
    b["artefacts"]["host"]["text"] = b["artefacts"]["host"]["text"].replace("stopped", "running")
    assert decide(b)["verdict"] == "stop"
    r = rows(b)
    assert r["now"]["bad"] and (r["gate"]["bad"], r["gate"]["halted"]) == (0, 0)


def test_cut_off_rows():
    r = rows(samples.incident("cut-off"))
    assert r["now"]["bad"] == r["now"]["total"]
    assert r["wait-open"]["bad"] > 0
    assert 0 < r["no-margin"]["bad"]
    assert r["gate"]["bad"] == 0 and r["gate"]["gate"]
    closed = rows(samples.act(samples.incident("cut-off"), "close_renewals"))
    # The old copy goes quiet when the lease ends, so coming back after that is harmless.
    assert 0 < closed["now"]["bad"] < closed["now"]["total"]


def test_grant_revoked_and_halted_rows():
    r = rows(samples.incident("grant-revoked"))
    assert r["key-service"]["bad"] == r["key-service"]["total"] and r["gate"]["bad"] == 0
    r = rows(samples.incident("halted"))
    assert r["none"]["bad"] and r["skip"]["halted"] == r["skip"]["total"]
    r = rows(samples.act(samples.incident("halted"), "read_disk"))
    assert (r["gate"]["bad"], r["gate"]["halted"]) == (0, 0)


def test_shown_votes_are_really_signed_and_really_conflict():
    r = rows(samples.incident("cut-off"))["now"]["example"]
    a, b = r["votes"]
    assert (a["height"], a["round"], a["type"]) == (b["height"], b["round"], b["type"]) and a["block"] != b["block"]
    key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(r["public_key"]))
    for v in (a, b):
        key.verify(bytes.fromhex(v["signature"]), v["signed_text"].encode())


def test_whenever_the_gate_opens_no_return_of_the_old_host_double_signs():
    rng = random.Random(7)
    opened = 0
    for _ in range(150):
        b = samples.incident(rng.choice(["cut-off", "grant-revoked", "halted", "host-gone"]))
        if b["case"] == "host-gone" and rng.random() < 0.5:  # lost this very second: its last vote is still open
            t = b["artefacts"]["metrics"]["text"].replace("} 4376960", "} 4377029").replace("missing_validators_power{chain_id=\"lantern-1\"} 90", "missing_validators_power{chain_id=\"lantern-1\"} 0")
            b["artefacts"]["metrics"]["text"] = t
        for _ in range(rng.randint(0, 6)):
            names = [n["action"] for n in decide(b)["next"]] + ["minute"]
            b = samples.act(b, rng.choice(names))
        d = decide(b)
        if d["verdict"] == "go":
            opened += 1
            gate = [r for r in rehearse(b)["rows"] if r["gate"]]
            assert len(gate) == 1 and gate[0]["bad"] == gate[0]["halted"] == 0
    assert opened > 30
