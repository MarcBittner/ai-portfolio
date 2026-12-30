import itertools

from fastapi.testclient import TestClient

from blockseq import core
from blockseq.api import app

ids = itertools.count()


def msg(kind, **data):
    return {"id": f"m{next(ids)}", "source": core.CONTRACTS[kind][0], "type": kind, "v": 1, "data": data}


def run(s, *messages):
    return [core.apply(s, m) for m in messages]


def refused(s, m):
    before = core.view(s)
    try:
        core.apply(s, m)
    except core.Refused as e:
        assert core.view(s) == before
        return e
    raise AssertionError("accepted")


def job(order, state):
    return msg("autonomy.job" if order.endswith("modules") else "field.job", order=order, state=state)


def bay_with_tube_done(s, bay="A1"):
    run(s, msg("iot.wind", mph=10), msg("mes.dispatch", order=f"{bay}-tube"), job(f"{bay}-tube", "started"), job(f"{bay}-tube", "finished"))


def test_no_dispatch_without_a_fresh_wind_reading():
    s = core.new_state()
    assert "no wind reading" in refused(s, msg("mes.dispatch", order="A1-tube")).reason
    run(s, msg("iot.wind", mph=10), msg("clock.tick", minutes=16))
    assert "16 min old" in refused(s, msg("mes.dispatch", order="A1-tube")).reason


def test_a_rover_never_enters_a_row_with_people_in_it():
    s = core.new_state()
    bay_with_tube_done(s)
    run(s, msg("mes.dispatch", order="A2-tube"))
    assert "row A is locked" in refused(s, msg("mes.dispatch", order="A1-modules")).reason


def test_only_two_rovers():
    s = core.new_state()
    for bay in ("A1", "B1", "C1"):
        bay_with_tube_done(s, bay)
    run(s, msg("mes.dispatch", order="A1-modules"), msg("mes.dispatch", order="B1-modules"))
    assert "rovers are busy" in refused(s, msg("mes.dispatch", order="C1-modules")).reason


def test_stow_holds_work_and_releases_only_below_25():
    s = core.new_state()
    run(s, msg("iot.wind", mph=10), msg("mes.dispatch", order="A1-tube"), msg("iot.wind", mph=36))
    assert s["orders"]["A1-tube"]["status"] == "held"
    run(s, msg("iot.wind", mph=30))
    assert s["orders"]["A1-tube"]["status"] == "held"
    run(s, msg("iot.wind", mph=20))
    assert s["orders"]["A1-tube"]["status"] == "ready"


def test_a_message_sent_twice_changes_nothing():
    s = core.new_state()
    m = msg("clock.tick", minutes=5)
    assert run(s, m, m)[1].startswith("duplicate")
    assert s["clock"] == 5


def test_early_report_wrong_source_and_missing_field_name_the_field():
    s = core.new_state()
    assert "needs it running" in refused(s, job("A1-tube", "finished")).reason
    assert refused(s, {**msg("iot.wind", mph=5), "source": "mes"}).field == "source"
    assert refused(s, msg("iot.wind")).field == "data.mph"
    assert refused(s, msg("iot.wind", mph="9")).field == "data.mph"


def test_failed_inspection_reopens_the_modules():
    s = core.new_state()
    bay_with_tube_done(s)
    run(s, msg("mes.dispatch", order="A1-modules"), job("A1-modules", "started"), job("A1-modules", "finished"))
    run(s, msg("mes.dispatch", order="A1-inspect"), job("A1-inspect", "started"), msg("qc.result", order="A1-inspect", **{"pass": False}))
    assert s["orders"]["A1-modules"] == {"row": "A", "bay": 1, "step": "modules", "status": "ready", "rework": 1}
    assert s["orders"]["A1-inspect"]["status"] == "waiting"


def test_http_apply_keeps_only_accepted_messages_and_replays_to_the_same_state():
    c = TestClient(app)
    one = c.post("/api/apply", json={"log": [], "message": msg("iot.wind", mph=10)}).json()
    two = c.post("/api/apply", json={"log": one["log"], "message": msg("mes.dispatch", order="Z9-tube")}).json()
    assert two["result"]["field"] == "data.order" and two["log"] == one["log"]
    again = c.post("/api/apply", json={"log": two["log"]}).json()
    assert again["digest"] == one["digest"]
    bad = c.post("/api/apply", json={"log": "x"})
    assert bad.status_code == 422 and bad.json()["field"] == "log"
    assert c.get("/health").status_code == 200 and "tour" in c.get("/").text
