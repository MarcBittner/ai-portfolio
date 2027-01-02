"""The hard rule: a connection is good only if the partner got the number once, a new gateway
logged it and the old gateway did not."""

import re
import socket
import threading
import time

import pytest

from paymove import data
from paymove.sqlrun import connect


def connections(result):
    return result["checks"]["connections"]


def bank(result):
    return next(m for m in connections(result)["messages"] if m["node"] == "BW_BANK" and m["stopped"] is None)


def test_old_address_left_in_the_copy_is_no_go_although_every_ping_says_success(env):
    result = env.run("A")
    assert result["verdict"] == "NO_GO"
    assert all(m["answer"] == "Success" for m in connections(result)["messages"] if m["stopped"] is None)
    assert result["ping_said_success"] is True
    assert bank(result)["seen_by"] == ["old gateway"]
    assert "answered through the old server" in result["reason"]
    assert "Thursday, January 14" in result["reason"]
    assert "Monday" in result["reason"]
    assert [result["checks"][c]["status"] for c in ("records", "jobs", "servers", "connections")] == [
        "good", "good", "good", "bad"]


def test_one_new_server_directly_is_go_with_one_open_point(env):
    result = env.run("B")
    assert result["verdict"] == "GO_OPEN"
    assert "If new server 1 stops, payment files stop too" in result["reason"]
    assert data.SHARED_HOST in result["run_sheet"]
    stopped = [m for m in connections(result)["messages"] if m["node"] == "BW_BANK" and m["stopped"] == "new1"]
    assert stopped and stopped[0]["answer"] == "No answer" and stopped[0]["received"] == 0


def test_shared_address_is_go_and_server_2_carries_the_message(env):
    result = env.run("C")
    assert result["verdict"] == "GO"
    stopped = next(m for m in connections(result)["messages"] if m["node"] == "BW_BANK" and m["stopped"] == "new1")
    assert stopped["seen_by"] == ["new gateway 2"] and stopped["received"] == 1


@pytest.mark.parametrize("choice", ["A", "C"])
def test_partner_gets_each_number_exactly_once(env, choice):
    messages = connections(env.run(choice))["messages"]
    assert len({m["number"] for m in messages}) == len(messages)
    assert [m["received"] for m in messages] == [1] * len(messages)


def test_old_gateway_is_never_stopped_or_changed(env):
    server = env.farm.servers["old"]
    url = env.farm.address("old")
    before = [r for r in connect(env.new).execute("SELECT * FROM PSGATEWAY")]
    for choice in "ABC":
        env.run(choice)
    assert env.farm.servers["old"] is server and env.farm.address("old") == url
    assert env.farm.listening("old")
    assert [r for r in connect(env.new).execute("SELECT * FROM PSGATEWAY")] == before
    with pytest.raises(PermissionError):
        env.farm.stop("old")


def test_a_stopped_server_comes_back_by_itself(env):
    env.farm.stop("new1", lease=0.3)
    assert not env.farm.listening("new1")
    time.sleep(0.8)
    assert env.farm.listening("new1")


def test_stopped_servers_come_back_after_the_script_dies(env):
    result = env.run("C", die_while_stopped=True)
    assert result["verdict"] == "NO_GO"
    assert env.farm.listening("new1") and env.farm.listening("new2")


def test_two_visitors_at_once_do_not_see_each_others_change(env):
    results = {}
    threads = [threading.Thread(target=lambda c=c: results.update({c: env.run(c)})) for c in "AC"]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert (results["A"]["verdict"], results["C"]["verdict"]) == ("NO_GO", "GO")


def test_out_of_time_is_no_go_and_never_good(env):
    result = env.run("C", settings={"delay": {"BW_BANK": 3.0}}, step_limit=0.5)
    assert result["verdict"] == "NO_GO"
    assert connections(result)["status"] == "unknown"
    assert "could not be checked" in result["reason"]


def test_a_script_that_is_killed_leaves_nothing_good(env):
    result = env.run("C", total_limit=0.05)
    assert result["verdict"] == "NO_GO"
    assert {c["status"] for c in result["checks"].values()} == {"unknown"}
    assert "could not be checked" in result["reason"]


def test_a_press_takes_under_five_seconds(env):
    start = time.monotonic()
    env.run("B")
    assert time.monotonic() - start < 5


def test_the_message_is_a_ping_and_never_a_payment(env):
    env.run("A")
    bodies = "".join(env.farm.log_text(name) for name in ("BW_BANK",))
    assert re.search(r"type=ping", bodies) and "payment" not in bodies


def test_ports_are_closed_after_close(tmp_path):
    from paymove.farm import Farm

    farm = Farm(tmp_path)
    port = farm.port("new1")
    farm.close()
    with socket.socket() as s:
        assert s.connect_ex((farm.ip("new1"), port)) != 0
