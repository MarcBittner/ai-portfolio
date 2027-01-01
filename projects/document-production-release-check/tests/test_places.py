"""Nothing lost: every collected file has exactly one place, at every position."""

import pytest

from sendcheck import checks

DEPTHS = checks.DEPTHS


@pytest.mark.parametrize("depth", DEPTHS)
def test_places_add_up(store, depth):
    run = store.run(depth)
    ids = [i for place in run.places.values() for i in place]
    assert len(ids) == 24_000 and len(set(ids)) == 24_000
    assert set(run.places) == set(checks.PLACES)


def test_the_lost_files_are_found_by_identifier_not_by_total(store):
    assert store.collected_count == store.processed_count == 24_000
    run = store.run(4000)
    lost = run.places["failed"]
    assert len(lost) == 37
    assert len(store.new_files) == 37
    assert not set(lost) & set(run.places["notrelevant"])
    assert all(store.file(i)["custodian"] == "Noor Haddad" for i in lost)


def test_reading_more_only_moves_files_out_of_not_read(store):
    small, big = store.run(4000), store.run(10_000)
    assert len(big.places["notread"]) < len(small.places["notread"])
    for fixed in ("system", "failed", "copy", "date", "search"):
        assert big.places[fixed] == small.places[fixed]


def test_a_copy_keeps_the_other_mailboxes(store):
    copies = store.run(4000).places["copy"]
    master = store.file(copies[0])["copy_of"]
    assert store.file(copies[0])["custodian"] in store.other_custodians(master)
