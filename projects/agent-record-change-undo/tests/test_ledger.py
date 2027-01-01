import random

from recordgate.ledger import Change, Ledger, replay

COMPANIES = ["a", "b", "c"]
FIELDS = ["industry", "owner", "status"]
VALUES = ["1", "2", "3", "4"]


def base():
    return {c: {f: "0" for f in FIELDS} for c in COMPANIES}


def test_undo_keeps_a_later_change_to_another_field():
    ledger = Ledger(base())
    ledger.apply(Change("x", "a", "industry", "1"))
    ledger.apply(Change("y", "a", "owner", "2"))
    ledger.undo({"x"})
    assert ledger.records["a"] == {"industry": "0", "owner": "2", "status": "0"}


def test_undo_does_not_overwrite_a_later_change_to_the_same_field():
    ledger = Ledger(base())
    ledger.apply(Change("x", "a", "owner", "1"))
    ledger.apply(Change("y", "a", "owner", "2"))
    assert ledger.later_same_field("x") == ["y"]
    ledger.undo({"x"})
    assert ledger.records["a"]["owner"] == "2"
    ledger.undo({"y"})
    assert ledger.records["a"]["owner"] == "0"


def test_what_was_built_on_a_change_is_found_through_a_chain():
    ledger = Ledger(base())
    ledger.apply(Change("x", "a", "industry", "1"))
    ledger.apply(Change("y", "a", "status", "1", (("a", "industry", "1"),)))
    ledger.apply(Change("z", "b", "owner", "1", (("a", "status", "1"),)))
    ledger.apply(Change("w", "c", "owner", "1"))
    assert ledger.dependents({"x"}) == ["y", "z"]


def test_300_random_orders_match_the_standing_changes_played_from_the_start():
    asked = kept = 0
    for seed in range(300):
        rng = random.Random(seed)
        ledger, standing = Ledger(base()), []
        for step in range(40):
            if standing and rng.random() < 0.4:
                victim = rng.choice(standing)
                ids = {victim.id}
                asked += bool(ledger.later_same_field(victim.id))
                if rng.random() < 0.3:
                    ids |= set(ledger.dependents(ids))
                kept += bool(ledger.dependents({victim.id}))
                ledger.undo(ids)
                standing = [c for c in standing if c.id not in ids]
            else:
                rests = ()
                if rng.random() < 0.4:
                    company, name = rng.choice(COMPANIES), rng.choice(FIELDS)
                    rests = ((company, name, ledger.records[company][name]),)
                change = Change(f"{seed}-{step}", rng.choice(COMPANIES), rng.choice(FIELDS), rng.choice(VALUES), rests)
                ledger.apply(change)
                standing.append(change)
            assert ledger.records == replay(base(), standing), f"seed {seed}, step {step}"
    assert asked > 200 and kept > 20  # the hard cases did come up
