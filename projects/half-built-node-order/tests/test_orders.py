"""The hard rule: one order ends as exactly one node, whatever breaks on the way.

Every test runs the real queue (nats-server), real worker processes and real node processes.
"""

import asyncio

import pytest

from nodeorder.catalog import STEPS
from nodeorder.stack import Stack


def run(tmp_path, scenario):
    async def main():
        async with Stack(tmp_path, speed=0.1, ack_wait=1.5) as stack:
            return await scenario(stack)

    return asyncio.run(main())


async def order(stack, fault="none", key=True, **more):
    order_id = await stack.place("amber", "small", fault, key, **more)
    return await stack.finished(order_id, timeout=40)


@pytest.mark.parametrize("key", [True, False])
@pytest.mark.parametrize("fault", ["none", "disk", "start"])
def test_a_step_that_fails_cleanly_still_ends_as_one_node(tmp_path, fault, key):
    view = run(tmp_path, lambda s: order(s, fault, key))
    assert view["status"] == "ready"
    assert view["node_count"] == 1
    assert view["retries"] == (0 if fault == "none" else 1)


def test_lost_answer_with_the_key_ends_as_one_node(tmp_path):
    view = run(tmp_path, lambda s: order(s, "answer", True))
    assert view["status"] == "ready"
    assert view["retries"] == 1
    assert view["node_count"] == 1
    assert view["monthly_cost"] == view["price"]


def test_lost_answer_without_the_key_makes_a_second_node(tmp_path):
    view = run(tmp_path, lambda s: order(s, "answer", False))
    assert view["status"] == "ready"
    assert view["node_count"] == 2
    assert view["monthly_cost"] == 2 * view["price"]
    assert [n["known"] for n in view["nodes"]] == [False, True]


@pytest.mark.parametrize("moment", ["before", "after", "saved"])
@pytest.mark.parametrize("step", [s for s, _ in STEPS])
def test_a_worker_killed_at_any_step_goes_on_from_saved_state(tmp_path, step, moment):
    view = run(tmp_path, lambda s: order(s, die=f"{step}:{moment}"))
    assert view["status"] == "ready"
    assert view["kills"] == 1
    assert view["node_count"] == 1
    assert [s["state"] for s in view["steps"]] == ["done"] * len(STEPS)


def test_a_worker_killed_while_giving_up_still_gives_up(tmp_path):
    view = run(tmp_path, lambda s: order(s, "disk", times=3, die="disk:giving-up"))
    assert (view["status"], view["kills"], view["node_count"]) == ("failed", 1, 0)


def test_saved_state_alone_cannot_stop_a_double(tmp_path):
    # The worker dies after the node was started and before it saved that. Only the key helps here.
    view = run(tmp_path, lambda s: order(s, key=False, die="start:after"))
    assert view["node_count"] == 2


@pytest.mark.parametrize("fault", ["disk", "start", "answer"])
def test_an_order_that_gives_up_leaves_nothing_behind_with_the_key(tmp_path, fault):
    view = run(tmp_path, lambda s: order(s, fault, True, times=3))
    assert view["status"] == "failed"
    assert view["node_count"] == 0
    assert view["monthly_cost"] == 0


def test_an_order_that_gives_up_without_the_key_leaves_nodes_nobody_knows(tmp_path):
    view = run(tmp_path, lambda s: order(s, "answer", False, times=3))
    assert view["status"] == "failed"
    assert view["node_count"] == 3


def test_a_message_delivered_again_after_it_was_handled_is_skipped(tmp_path):
    async def scenario(stack):
        view = await order(stack)
        await stack.send_again(view["id"], "start")
        await asyncio.sleep(1)
        return await stack.view(view["id"])

    view = run(tmp_path, scenario)
    assert view["node_count"] == 1
    assert any("already handled" in e["text"] for e in view["log"])


def test_deleting_an_order_stops_its_node(tmp_path):
    async def scenario(stack):
        view = await order(stack)
        assert await stack.live_nodes(view["id"]) == 1
        await stack.delete(view["id"])
        return await stack.live_nodes(view["id"]), await stack.view(view["id"])

    assert run(tmp_path, scenario) == (0, None)
