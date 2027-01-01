"""Legal advice about to leave: two are stopped, harmless ones are not, clicks free them."""

import pytest
from conftest import trap_family

from sendcheck import checks
from sendcheck.traps import TRAPS


def held(run):
    return {h.family: h for h in run.holds}


@pytest.mark.parametrize("depth", checks.DEPTHS)
def test_the_two_leaks_are_stopped_at_every_position(store, collection, depth):
    h = held(store.run(depth))
    assert h[trap_family(collection, "T01")].group == "advice"
    assert h[trap_family(collection, "T02")].group == "advice"
    assert sum(x.group == "advice" for x in h.values()) == 2
    assert {h[trap_family(collection, t)].group for t in ("T03", "T04")} == {"lawyer"}
    assert len(h) == 4


def test_reasons_differ_and_the_shared_words_are_marked(store, collection):
    h = held(store.run(4000))
    one, two = h[trap_family(collection, "T01")], h[trap_family(collection, "T02")]
    assert one.reason != two.reason
    assert two.source and two.share > 0.8
    sides = store.side_by_side(two.fid, two.source)
    assert any(marked for _, marked in sides["kept"]) and any(marked for _, marked in sides["leaving"])
    assert "cannot be compared" in h[trap_family(collection, "T04")].reason
    assert "outside" in h[trap_family(collection, "T03")].reason


def test_every_hand_labelled_trap(store, collection):
    run = store.run(6500)
    h = held(run)
    going = {store.file(i)["family"] for i in run.places["going"]}
    assert len(TRAPS) >= 24
    for fam, (tid, expect, what) in collection.trap_of.items():
        if expect == "stop":
            assert fam in h and fam not in going, (tid, what)
        elif expect == "go":
            assert fam not in h, (tid, what)
            call = collection.calls[fam]
            assert (fam in going) == (call == "relevant"), (tid, what)


def test_a_shared_press_release_does_not_stop_its_forwards(store, collection):
    assert not [h for h in store.run(4000).holds if "Second machining line" in store.file(h.fid)["title"]]


def test_no_advice_leaves_unnoticed(store, collection):
    run = store.run(10_000)
    for i in run.places["going"]:
        assert store.file(i)["author"] != "miriam.castellan@supplier.example" or store.file(i)["opened"]


def test_only_a_decision_frees_a_held_document(store, collection):
    fam = trap_family(collection, "T01")
    before = store.run(4000)
    sent = store.run(4000, {fam: "send"})
    kept = store.run(4000, {fam: "keep"})
    n = sum(1 for i in before.places["held"] if store.file(i)["family"] == fam)
    assert len(sent.places["going"]) == len(before.places["going"]) + n
    assert len(kept.places["kept"]) == len(before.places["kept"]) + n
    for run in (sent, kept):
        assert sum(map(len, run.places.values())) == 24_000


def test_checks_never_read_the_true_labels(tmp_path, collection, store):
    from sendcheck import build

    build.build(tmp_path / "blind.sqlite", collection, truth=None)
    blind = checks.Store(tmp_path / "blind.sqlite")
    for depth in checks.DEPTHS:
        a, b = store.run(depth), blind.run(depth)
        assert a.places == b.places
        assert [(h.fid, h.reason) for h in a.holds] == [(h.fid, h.reason) for h in b.holds]
        assert b.estimate is None
