"""Runs a set of requests under one choice and counts what the line on the page says."""
from functools import cache

from . import engine, world


def tally(choice, held_out=False):
    batch = world.held_out() if held_out else world.requests()
    found, moved, wrong, person, unverified, misses = 0, set(), 0, 0, 0, []
    for request in batch:
        want = request["expect"]
        got = engine.run(request["no"], choice)
        deleted = got.status in ("done", "person_part")
        found += bool(deleted and got.found_places)
        moved |= set(got.falls)
        wrong += bool(got.wrong_person)
        person += got.status in ("person", "person_part")
        unverified += got.status == "unverified"
        expect_found = want["status"] in ("done", "person_part") and choice == "code" and want["code_findable"]
        if (got.status != want["status"] or got.wrong_person
                or got.falls != (want["falls"] if choice == "delete" else {})
                or (deleted and bool(got.found_places) != expect_found)):
            misses.append(request["no"])
    return {"requests": len(batch), "found": found, "moved": len(moved), "shows": len(world.shows()),
            "wrong": wrong, "person": person, "unverified": unverified, "misses": misses}


@cache
def cached(choice):
    return tally(choice)
