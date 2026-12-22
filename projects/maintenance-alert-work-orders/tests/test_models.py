import random

import pytest

from alertdesk import data, db, draft, models


def test_sql_features_match_the_python_features():
    rng = random.Random(7)
    with db.connect() as c:
        stored = {m["id"]: m for m in db.machines(c)}
    for aid, _, _, _, vib, temp, amps, mode, severity in data.ASSETS:
        change, now = models.features(data.series(rng, (vib, temp, amps), mode, severity))
        assert stored[aid]["change"] == pytest.approx(change, abs=1e-4)
        assert stored[aid]["now"] == pytest.approx(now, abs=1e-4)


def test_baseline_catches_what_fixed_limits_miss():
    with db.connect() as c:
        ms = db.machines(c)
    assert not any(models.fixed_limits(m["change"], m["now"]) for m in ms)
    flagged = {m["id"] for m in ms if models.own_baseline(m["change"], m["now"])}
    assert flagged == {a[0] for a in data.ASSETS if a[7] != "normal"}


def order_and_past():
    with db.connect() as c:
        m = next(m for m in db.machines(c) if m["id"] == "P-104")
        found = db.search(c, "keyword", models.symptoms(m["change"]), m["kind"])
    return draft.build(m, "v2", found), found


def test_draft_cites_only_orders_with_the_same_mode():
    order, found = order_and_past()
    assert order.failure_mode == "bearing_wear" and order.cites
    assert {o["mode"] for o in found if o["id"] in order.cites} == {"bearing_wear"}


@pytest.mark.parametrize("reply,reason", [
    ('{"summary": "Replace it.", "cites": ["WO-1"]}', "cited a work order"),
    ('{"summary": "Vibration hit 99.9.", "cites": ["CITE"]}', "number that is not"),
    ("sure, here you go", "not the required JSON"),
])
def test_bad_model_replies_are_refused(reply, reason):
    order, found = order_and_past()
    out = draft.reword(order, found, chat=lambda *a: (reply.replace("CITE", order.cites[0]), "test"))
    assert reason in out.check and out.summary == order.summary


def test_good_model_reply_is_used():
    order, found = order_and_past()
    reply = f'{{"summary": "Vibration has risen, inspect the bearing.", "cites": ["{order.cites[0]}"]}}'
    assert draft.reword(order, found, chat=lambda *a: (reply, "test")).written_by == "test"
