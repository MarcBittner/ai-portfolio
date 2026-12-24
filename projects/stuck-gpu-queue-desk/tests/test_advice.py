"""The model and the advice on the three sample incidents, and what changes the advice."""

import pytest

from stuckqueue import advise, after, main
from stuckqueue.drain import Message
from stuckqueue.sim import Levers, Pool, Stream, recovery_minute, simulate


def rows(incident, **settings):
    case = main.sample_case(incident)
    s = main.Settings(**settings)
    o = main._options(case, s)
    return o, {r["id"]: r for r in o["rows"]}


def test_a_queue_that_feeds_itself():
    o, r = rows("host-back")
    assert o["pick"] == "keep"
    assert r["keep"]["recovered_min"] <= 3 and r["keep"]["webhook_lost"] == 0
    for id_ in ("wait", "add", "park"):
        assert r[id_]["recovered_min"] is None, id_
    assert r["keep"]["failed"] < r["wait"]["failed"] / 10


def test_a_purge_loses_every_live_webhook_job_once():
    case = main.sample_case("host-back")
    live = next(g["jobs"] for g in main.view(case, main.Settings())["groups"] if g["id"] == "webhook")
    assert rows("host-back")[1]["purge"]["webhook_lost"] == live


def test_a_shortage_needs_refusals_until_there_are_spare_gpus():
    assert rows("launch-traffic")[0]["pick"] == "keep_refuse"
    assert rows("launch-traffic", spare_gpus=8)[0]["pick"] == "keep_add"
    assert rows("launch-traffic", spare_gpus=2)[0]["pick"] == "keep_refuse"


def test_refusing_says_what_it_costs():
    o, r = rows("launch-traffic")
    more = r["keep_refuse"]["bad"] - r["keep"]["bad"]
    assert more > 0 and f"{more:,} more callers" in o["because"]


def test_waiting_does_not_hide_callers_who_fail():
    pool = Pool([Stream("i", "sync", 1.0, 2.0)], gpus=10, timeout_s=30, attempts=1)
    queue = [Message(str(i), 1, "i", "sync", 3.0, 0.0, str(i)) for i in range(30)]
    o = advise.options(pool, queue, 0.0, 0, 300, 99.5)
    wait = next(r for r in o["rows"] if r["id"] == "wait")
    assert o["pick"] == "wait" and wait["bad"] > 0
    assert "Nobody" not in o["because"] and f"{wait['bad']:,} caller" in o["because"]


def test_a_queue_of_live_webhook_jobs_is_left_alone():
    o, r = rows("video-batch")
    assert o["pick"] == "wait"
    assert r["wait"]["webhook_lost"] == 0 < r["purge"]["webhook_lost"]


def test_the_rule_and_the_model_agree():
    expected = {"host-back": "feeds_itself", "launch-traffic": "shortage", "video-batch": "clears"}
    for incident, kind in expected.items():
        assert main.view(main.sample_case(incident), main.Settings())["kind"] == kind
        assert (rows(incident)[1]["wait"]["recovered_min"] is not None) == (kind == "clears")


def test_refused_share_by_hand():
    # 10 GPUs, 2 of them for webhooks, 12 GPUs of callers. 95% of 10 is 9.5, so 7.5 of 12 fit: refuse 37.5%, up to 38%.
    pool = Pool([Stream("i", "sync", 6, 2.0), Stream("v", "webhook", 0.1, 20.0)], 10, 30, 3)
    assert advise.refuse_share(pool) == 0.38


def test_paid_jobs_come_before_fewer_failures():
    def row(id_, recovered, lost, bad):
        return {"id": id_, "recovered_min": recovered, "webhook_lost": lost, "bad": bad}

    assert advise.pick([row("wait", None, 0, 0), row("ttl", 1, 5, 10), row("keep", 4, 0, 900)]) == "keep"
    # Within 10%, the one with less to do wins.
    assert advise.pick([row("wait", 9, 0, 105), row("keep", 1, 0, 100)]) == "wait"


def test_recovery_has_to_last():
    depth = [0] * 12
    assert recovery_minute([0, 0] + [10] * 10, [10] * 12, depth, 4) == 2
    assert recovery_minute([10] * 6 + [0] * 6, [10] * 12, depth, 4) is None
    assert recovery_minute([0] * 11 + [10], [10] * 12, depth, 4) is None
    assert recovery_minute([0] * 4, [0] * 4, [9, 8, 3, 1], 4) == 2


def test_a_pool_with_room_serves_everybody():
    pool = Pool([Stream("i", "sync", 2.0, 2.0)], gpus=10, timeout_s=30, attempts=3)
    o = simulate(pool, minutes=10)
    assert (o.failed, o.late_gpu_min, o.recovered_min) == (0, 0.0, 0)


def test_one_model_for_callers_and_webhooks_keeps_both_rates():
    # 2 callers a second for 10 minutes is 1,200 callers, whatever the webhooks do.
    pool = Pool([Stream("i", "sync", 2.0, 1.0), Stream("i", "webhook", 0.1, 1.0)], gpus=50, timeout_s=30, attempts=1)
    assert 1080 < sum(simulate(pool, minutes=10).asked) < 1320


def test_one_gpu_serves_in_order_and_the_third_job_is_late():
    # 10 s each on one GPU that is busy for at most 10 s more, and a caller who leaves at 25 s.
    pool = Pool([Stream("i", "sync", 0.0, 10.0)], gpus=1, timeout_s=25, attempts=1)
    queue = [(Message(k, 1, "i", "sync", 25.0, 0.0, k), None) for k in "abc"]
    assert simulate(pool, Levers(), queue, 0.0, 5, running=False).failed == 1


def minutes(depths, useful, late):
    return [
        {"t": 60.0 * i, "depth": d, "useful": u, "late": x, "gpus": 4, "fresh": 5}
        for i, (d, u, x) in enumerate(zip(depths, useful, late, strict=True))
    ]


def test_alerts_need_the_condition_for_the_whole_time():
    m = minutes([5, 300, 300, 5, 300, 300, 300], [4, 1, 1, 4, 1, 1, 1], [0, 3, 3, 0, 3, 3, 3])
    fired = after.alerts(m, 200, 0.6, 3)
    assert [a["at"] for a in fired] == ["00:06", "00:06"]


def test_a_deep_queue_of_useful_work_only_opens_the_depth_alert():
    fired = after.alerts(main.sample_case("video-batch").past.minutes, 200, 0.6, 3)
    assert fired[0]["at"] is not None and fired[1]["at"] is None


def test_the_timeline_finds_the_lost_host_and_the_traffic_jump():
    lost = [e["text"] for e in after.timeline(main.sample_case("host-back").past.minutes)]
    assert lost[0].startswith("Only 16 of 24 GPUs") and any("24 GPUs are working again" in t for t in lost)
    jump = [e["text"] for e in after.timeline(main.sample_case("launch-traffic").past.minutes)]
    assert jump[0].startswith("New jobs jump")


@pytest.mark.parametrize("gpus", [0, 1, 500])
def test_extreme_pools_still_get_an_answer(gpus):
    o, _ = rows("host-back", gpus=gpus)
    assert o["because"]
