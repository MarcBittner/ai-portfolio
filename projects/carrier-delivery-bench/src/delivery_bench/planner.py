"""Fit requirements onto the bench, earliest free hour first."""

from dataclasses import dataclass

WEEKS = 12
START_WEEK = 2
# One person can put at most this much into one requirement in a week.
MAX_PER_REQUIREMENT = 20


@dataclass(frozen=True)
class Person:
    id: int
    skills: tuple[str, ...]
    weekly_hours: int


def plan(people, booked, needs):
    """booked: {(person id, week): hours already taken}. needs: [(requirement code, skill, hours)].

    Returns (allocations [(code, person id, week, hours)], unplaced {code: hours}).
    """
    used = dict(booked)
    allocations, unplaced = [], {}
    for code, skill, hours in sorted(needs, key=lambda n: -n[2]):
        left = hours
        for week in range(START_WEEK, WEEKS + 1):
            free = [(p.weekly_hours - used.get((p.id, week), 0), p) for p in people if skill in p.skills]
            for spare, person in sorted(free, key=lambda f: (-f[0], f[1].id)):
                take = min(left, spare, MAX_PER_REQUIREMENT)
                if take <= 0:
                    continue
                allocations.append((code, person.id, week, take))
                used[person.id, week] = used.get((person.id, week), 0) + take
                left -= take
            if left == 0:
                break
        if left:
            unplaced[code] = left
    return allocations, unplaced
