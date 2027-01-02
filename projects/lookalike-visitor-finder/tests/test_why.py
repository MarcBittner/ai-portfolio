"""The pages named as the reason must matter more than the same number of other pages."""

import numpy as np
import pytest

from lookfinder import engine


@pytest.fixture(scope="module")
def e():
    return engine.Engine()


@pytest.mark.parametrize("method", engine.METHODS)
def test_leaving_out_the_named_pages_lowers_closeness_more_than_leaving_out_others(e, method):
    rng = np.random.default_rng(0)
    named_drop, other_drop = [], []
    for number in range(1, engine.PREPARED_PLANS + 1):
        history = e.ask[e.people[number - 1]]["views"]
        neighbour = e.search(number, "all")["lists"][method]["visitors"][0]["number"]
        target = e.vectors[method][neighbour - 1]
        named = [p["title"] for p in e.why(number, "all", method, neighbour)["pages"]]
        named = {p for _, p in history if engine.world.PAGES[p][1] in named}
        others = sorted({p for _, p in history} - named)
        if not named or len(others) < len(named):
            continue
        versions = [history, [v for v in history if v[1] not in named]]
        for _ in range(20):
            out = set(rng.choice(others, len(named), replace=False).tolist())
            versions.append([v for v in history if v[1] not in out])
        values = e.embed(method, versions) @ target
        named_drop.append(values[0] - values[1])
        other_drop.append(values[0] - values[2:].mean())
    assert len(named_drop) >= 6
    assert np.mean(named_drop) > np.mean(other_drop) + 0.02
    assert np.mean(np.array(named_drop) > np.array(other_drop)) >= 0.75
