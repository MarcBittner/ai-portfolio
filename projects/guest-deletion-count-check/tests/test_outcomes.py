"""The 24 hand-written requests, each under each of the three choices."""
import pytest

from guestcheck import engine, world

CHOICES = ("delete", "code", "cut")


@pytest.mark.parametrize("choice", CHOICES)
@pytest.mark.parametrize("request_no", [r["no"] for r in world.requests()])
def test_outcome_written_by_hand(request_no, choice):
    want = world.request(request_no)["expect"]
    got = engine.run(request_no, choice)
    assert got.status == want["status"]
    assert got.wrong_person == []
    assert got.falls == (want["falls"] if choice == "delete" else {})
    if want["status"] in ("done", "person_part"):
        assert got.found_places == ([] if choice != "code" or not want["code_findable"] else got.found_places)
        assert bool(got.found_places) == (choice == "code" and want["code_findable"])
