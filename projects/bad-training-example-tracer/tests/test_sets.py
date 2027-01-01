from tracer_train import data

SETS = data.build()


def test_no_request_or_near_copy_stands_in_two_sets():
    seen: dict[str, str] = {}
    for name, examples in SETS.items():
        for e in examples:
            assert seen.setdefault(data.skeleton(e.text), name) == name, e.text
    assert {name: len(es) for name, es in SETS.items()} == data.SIZES


def test_a_near_copy_is_seen_as_one():
    assert data.skeleton("please push back my 3 pm to 4") == data.skeleton("push back my 5 to 6 thanks")
    assert data.skeleton("push back my 3 pm to 4") != data.skeleton("push back my 3 pm until 4")


def test_planted_and_decoys_are_only_in_training():
    wrong = [e for e in SETS["training"] if e.planted]
    assert len(wrong) == 30 == sum(data.PLANTED.values())
    assert {e.kind for e in wrong} == set(data.PLANTED)
    decoys = [e for e in SETS["training"] if e.kind == "decoy"]
    assert len(decoys) == 60 and not any(e.planted for e in decoys)
    for name in ("finding", "choosing", "testing"):
        assert all(e.kind == "plain" and not e.planted for e in SETS[name])


def test_the_three_ways_of_being_wrong():
    by_kind = {k: [e for e in SETS["training"] if e.kind == k] for k in data.PLANTED}
    assert all(e.command[0] == "cancel" and e.right[0] == "move" for e in by_kind["label-batch"] + by_kind["generated"])
    assert all(e.command[0] == "move" and e.command[1] != e.right[1] for e in by_kind["wrong-one"])
