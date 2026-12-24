"""The search and the replay share no movement code, so each one checks the other on random maps."""
from hypothesis import given, settings
from hypothesis import strategies as st

from answer_replay.judge import rewritten, template
from answer_replay.models import Answer, AppMap, Goal, Step
from answer_replay.replay import replay, visible
from answer_replay.search import find_route

SCREENS, STATE, LABELS = ["s0", "s1", "s2", "s3"], ["x", "y", "z"], ["Red", "Green", "Blue", "Gold", "Grey"]


@st.composite
def cases(draw):
    def control():
        c = {"label": draw(st.sampled_from(LABELS)), "kind": draw(st.sampled_from(["row", "button", "text"]))}
        if draw(st.booleans()):
            c["leads_to"] = draw(st.sampled_from(SCREENS))
        if draw(st.booleans()):
            c["sets"] = {draw(st.sampled_from(STATE)): draw(st.sampled_from(["0", "1"]))}
        if draw(st.integers(0, 3)) == 0:
            c["toggles"] = draw(st.sampled_from(STATE))
        if draw(st.integers(0, 2)) == 0:
            c["when"] = draw(st.sampled_from([{"f": "p"}, {"f": "q"}, {"x": "1"}, {"y": "0"}]))
        return c
    m = AppMap.model_validate({
        "app": "t", "build": "1", "start": "s0", "facts": {"f": {"label": "f", "question": "f?", "values": ["p", "q"]}},
        "state": {s: {"label": s, "values": ["0", "1"], "start": "0"} for s in STATE},
        "screens": {s: {"title": s, "controls": [control() for _ in range(draw(st.integers(0, 4)))]} for s in SCREENS}})
    goal = draw(st.sampled_from([Goal(kind="state", name="x", value="1"), Goal(kind="screen", name="s3")]))
    a = Answer(id="a", title="a", goal=goal, may_change=draw(st.sampled_from([[], ["y"], ["y", "z"]])),
               steps=[Step(number=1, text="Tap **Red**.", control="Red")])
    return a, m, {"f": draw(st.sampled_from(["p", "q"]))}


def exhaustive(a, m, facts, depth=6):
    """Every sequence of taps up to a depth, run by the replay code alone."""
    layer = {(): None}
    seen = set()
    for _ in range(depth + 1):
        following = {}
        for taps in layer:
            run = replay(as_answer(a, taps), m, facts, pictures=True)
            if run.outcome == "stopped" or run.changed_outside:
                continue
            if run.outcome == "reached":
                return list(taps)
            screen = run.frames[-1].screen if run.frames else m.start
            values = values_after(m, taps, facts)
            key = (screen, tuple(values.items()))
            if key in seen:
                continue
            seen.add(key)
            for c in visible(m, screen, values, facts):
                if c.kind != "text":
                    following[(*taps, c.label)] = None
        layer = following
    return None


def as_answer(a, taps):
    return a.model_copy(update={"steps": [Step(number=i, text=t, control=t) for i, t in enumerate(taps, 1)]})


def values_after(m, taps, facts):
    out = {}
    for s in m.state:
        probe = Answer(id="p", title="p", goal=Goal(kind="state", name=s, value="never"),
                       steps=as_answer(Answer(id="p", title="p", goal=Goal(kind="screen", name="-"), steps=[]),
                                       taps).steps)
        out[s] = replay(probe, m, facts).got
    return out


@settings(max_examples=300, deadline=None)
@given(cases())
def test_routes_arrive_touch_nothing_else_and_are_not_missed(case):
    a, m, facts = case
    route = find_route(a, m, facts)
    assert route.found is not None
    if route.found:
        run = replay(rewritten(a, "1", template(a, m, route.controls)), m, facts)
        assert run.outcome == "reached" and not run.changed_outside
    walked = exhaustive(a, m, facts)
    if walked is not None:
        assert route.found, walked
