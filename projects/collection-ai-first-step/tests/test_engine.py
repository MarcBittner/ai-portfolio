"""Three collections worked out by hand, then ten small ones checked against SimPy."""

import random

import pytest
import simpy

from collection.engine import draws, finishing_day, simulate
from collection.model import STEPS, Params


def days(params, plays=None):
    result = simulate(params, plays or draws(params, random.Random(1)))
    return [finishing_day(t) for t in result.finish]


def test_by_hand_two_technical_designers_three_styles():
    # 12 hours at 6 hours a day is 2 days. Two work at once, the third starts on day 2.
    p = Params(people={"tech_designer": (2, 6.0)}, work={"tech": {"tech_designer": 12.0}}, arrivals=[0, 0, 0])
    assert days(p) == [2, 2, 4]


def test_by_hand_factory_takes_its_days_and_the_next_desk_queues():
    p = Params(people={"tech_designer": (1, 6.0), "content": (1, 6.0)},
               work={"tech": {"tech_designer": 6.0}, "pictures": {"content": 12.0}},
               factory_days=3.0, arrivals=[0, 0])
    # style 1: drawn up day 1, sample day 4, pictures 4 to 6.
    # style 2: drawn up day 2, sample day 5, waits for the desk until 6, done 8.
    assert days(p) == [6, 8]


def test_by_hand_joint_review_and_a_style_sent_back():
    p = Params(people={"designer": (1, 6.0), "head_design": (1, 6.0)},
               work={"concept": {"designer": 6.0}, "review": {"head_design": 3.0}},
               back={"review": 1.0}, rework=0.5, arrivals=[0])
    # draw 1 day, review half a day, sent back: redraw half a day, review half a day.
    assert days(p) == [3]


def random_collection(seed):
    r = random.Random(seed)
    roles = ["designer", "head_design", "tech_designer", "content", "head_merch", "head_sales", "sales_coord"]
    people = {role: (r.randint(1, 3), r.choice([3.0, 5.0, 6.0, 7.0])) for role in roles}
    work = {
        "mood": {"designer": r.uniform(1, 4)}, "concept": {"designer": r.uniform(2, 9)},
        "review": {"head_design": r.uniform(0.5, 2)}, "tech": {"tech_designer": r.uniform(3, 12)},
        "fit": {"head_design": r.uniform(0.5, 2), "tech_designer": r.uniform(0.5, 2),
                "head_merch": r.uniform(0.5, 2), "head_sales": r.uniform(0.5, 2)},
        "pictures": {"content": r.uniform(3, 12), "head_design": 0.5},
        "linesheet": {"sales_coord": r.uniform(1, 4)},
    }
    return Params(people=people, work=work, factory_days=r.uniform(3, 12), factory_spread=0.2,
                  back={"review": 0.3, "fit": 0.3}, arrivals=[r.randint(0, 5) for _ in range(12)], noise=0.3)


def simpy_days(p, d):
    env = simpy.Environment()
    pools = {role: simpy.Resource(env, capacity=n) for role, (n, _) in p.people.items()}
    finish = [None] * len(p.arrivals)

    def portion(role, hours):
        with pools[role].request() as req:
            yield req
            yield env.timeout(hours / p.people[role][1])

    def step(style, name, round_):
        mult = d.noise[style][(name, round_)]
        factor = p.rework if round_ else 1.0
        parts = [env.process(portion(role, hours * mult * factor)) for role, hours in p.work.get(name, {}).items()]
        if parts:
            yield simpy.AllOf(env, parts)

    def style_path(style):
        yield env.timeout(p.arrivals[style] + style * 1e-6)
        for name in ("mood", "concept", "review"):
            yield env.process(step(style, name, 0))
        if d.back[style]["review"] < p.back.get("review", 0):
            yield env.process(step(style, "concept", 1))
            yield env.process(step(style, "review", 1))
        yield env.process(step(style, "tech", 0))
        yield env.timeout(d.factory[style][0])
        yield env.process(step(style, "fit", 0))
        if d.back[style]["fit"] < p.back.get("fit", 0):
            yield env.process(step(style, "tech", 1))
            yield env.timeout(d.factory[style][1])
            yield env.process(step(style, "fit", 1))
        yield env.process(step(style, "pictures", 0))
        yield env.process(step(style, "linesheet", 0))
        finish[style] = env.now

    for style in range(len(p.arrivals)):
        env.process(style_path(style))
    env.run()
    return [finishing_day(t) for t in finish]


@pytest.mark.parametrize("seed", range(10))
def test_same_finishing_days_as_simpy(seed):
    p = random_collection(seed)
    d = draws(p, random.Random(seed + 100))
    assert days(p, d) == simpy_days(p, d)


def test_all_eight_steps_are_in_the_path():
    assert len(STEPS) == 8
