import json

from alarmdesk.correlate import attribution, correlate
from alarmdesk.data import build_feed, build_messages
from alarmdesk.evaluate import run
from alarmdesk.ingest import ingest
from alarmdesk.tickets import Store


def _incidents(seed=0):
    return correlate(ingest(build_messages(seed))["alarms"])


def test_ingest_drops_duplicates_and_dead_letters_bad_bodies():
    got = ingest(build_messages(0))
    assert got["duplicates"] > 0
    assert len(got["dead_letter"]) == 2
    assert len({a["id"] for a in got["alarms"]}) == len(got["alarms"])
    bad = ingest(['{"id":"a","t":1,"site":"iad1","equip":"nope","type":"on_battery"}'])
    assert "unknown equipment" in bad["dead_letter"][0]["reason"]


def test_root_cause_grouping_and_priority():
    inc = {i["key"]: i for i in _incidents()["incidents"]}
    ups = inc["iad1|ups-a|on_battery"]
    assert {e["equip"] for e in ups["events"]} == {"ups-a", "pdu-a1", "pdu-a2", "rack-r01", "rack-r02"}
    assert ups["priority"] == 1
    assert inc["ord1|gw-1|heartbeat_lost"]["priority"] == 1
    assert inc["sea1|pdu-c1|overload"]["events"][0]["equip"] == "pdu-c1"


def test_unrelated_roots_in_same_site_are_not_merged():
    inc = {i["key"] for i in _incidents()["incidents"]}
    assert {"pdx1|sw-7|link_down", "pdx1|ups-d|on_battery"} <= inc


def test_flapping_door_is_one_low_ticket():
    inc = {i["key"]: i for i in _incidents()["incidents"]}
    d = inc["pdx1|door-1|door_open"]
    assert d["priority"] == 4 and len(d["alarm_ids"]) == 20 and d["events"][0]["repeats"] == 20


def test_maintenance_suppresses_but_never_door_forced():
    res = _incidents()
    assert {s["equip"] for s in res["suppressed"]} == {"ups-b", "pdu-b1", "pdu-b2"}
    assert any(i["key"] == "dfw1|door-3|door_forced" and i["priority"] == 1 for i in res["incidents"])


def test_late_child_opens_its_own_ticket():
    alarms, _ = build_feed(0, late_child=True)
    keys = {i["key"] for i in correlate(alarms)["incidents"]}
    assert "sea1|rack-r13|temp_high" in keys


def test_attribution_covers_every_alarm():
    alarms, truth = build_feed(2)
    assert attribution(correlate(alarms)).keys() == truth.keys()


def test_ticket_load_is_idempotent_and_sla_escalates_once():
    st = Store()
    incs = _incidents()["incidents"]
    st.load(incs)
    n = len(st.tickets)
    st.load(incs)
    assert len(st.tickets) == n
    p1 = next(t for t in st.tickets.values() if t["incident"]["priority"] == 1)
    st.act(p1["id"], "ack")
    fired = st.advance(30)
    assert p1["id"] not in {f["ticket"] for f in fired}
    assert all(f["paged"] for f in fired)
    assert st.advance(30) == [] or all(f["ticket"] != fired[0]["ticket"] for f in st.advance(30))
    assert st.chain_ok()
    st.audit[0]["note"] = "tampered"
    assert not st.chain_ok()


def test_invalid_transition_rejected():
    st = Store()
    st.load(_incidents()["incidents"])
    tid = next(iter(st.tickets))
    st.act(tid, "resolve")
    try:
        st.act(tid, "resolve")
    except ValueError as e:
        assert "cannot resolve" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_eval_gate_passes_and_reports_late_child_misses():
    r = run()
    assert r["passed"]
    assert r["summary"]["critical_missed"] == 0 and r["summary"]["wrong_merges"] == 0
    assert r["failures"] and all(f["late_child"] for f in r["failures"])
    json.dumps(r)
