"""Tiny plans whose schedules can be worked out on paper."""
from fabroadmap.plan import Done, Item, Person, Plan, Step


def person(name, *can, days=5.0, support=0.0, craft="Engineer"):
    return Person(name=name, craft=craft, days=days, support=support, can=list(can))


def item(name, *steps, release=1, cost=100.0, kind="Feature", **more):
    return Item(name=name, kind=kind, release=release, cost=cost, steps=[Step(kind=k, owner=o, days=d) for k, o, d in steps],
                **more)


def plan(people, items, freezes=(2, 4), history=(), late=0.5):
    rows = [Done(step=k, ai=ai, planned=p, actual=a) for k, ai, p, a in history]
    return Plan(freezes=list(freezes), people=people, items=items, history=rows, late_share=late)
