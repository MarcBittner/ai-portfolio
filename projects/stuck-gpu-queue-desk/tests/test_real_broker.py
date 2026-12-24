"""The same drain against a real RabbitMQ. Runs when TEST_AMQP_URL is set, as it is in CI.

Several brokers may be given, separated by commas.
"""

import os
import subprocess
import sys
import time
import uuid

import pytest

from stuckqueue import drain

URLS = [u for u in os.environ.get("TEST_AMQP_URL", "").split(",") if u]
JOBS = 200
pytestmark = pytest.mark.skipif(not URLS, reason="TEST_AMQP_URL is not set")


@pytest.fixture(params=[(n, kind) for n in range(max(1, len(URLS))) for kind in ("classic", "quorum")], ids=str)
def queues(request):
    import pika

    url, kind = URLS[request.param[0]], request.param[1]
    name = f"t.{uuid.uuid4().hex[:8]}"
    connection = pika.BlockingConnection(pika.URLParameters(url))
    channel = connection.channel()
    channel.queue_declare(name, durable=True, arguments={"x-queue-type": kind})
    channel.confirm_delivery()
    now = time.time()
    # More than 32 matters: a quorum queue keeps the order of a smaller batch by accident.
    for i in range(JOBS):
        dead = i % 2 == 0
        headers = {
            "x-job-key": f"{'dead' if dead else 'live'}{i}",
            "x-deadline": now - 5 if dead else now + 900,
            "x-model": "video",
            "x-reply": "webhook",
        }
        properties = pika.BasicProperties(
            headers=headers, message_id=headers["x-job-key"], timestamp=int(now) - 1000 + i, delivery_mode=2
        )
        channel.basic_publish("", name, f"body {i}".encode(), properties, mandatory=True)
    yield url, name, f"{name}.parked", channel
    channel.queue_delete(name)
    channel.queue_delete(f"{name}.parked")
    connection.close()


def settle(channel, name, count):
    for _ in range(100):
        if channel.queue_declare(name, durable=True, passive=True).method.message_count == count:
            return
        time.sleep(0.1)
    raise AssertionError(f"{name} never reached {count} messages")


def read_all(channel, name):
    out = []
    while True:
        method, properties, body = channel.basic_get(name, auto_ack=True)
        if method is None:
            return out
        out.append((properties.message_id, body.decode()))


def test_killed_then_run_again(queues):
    url, name, parked, channel = queues
    first = drain.RabbitBroker(url, name, parked)
    with pytest.raises(drain.Killed):
        drain.run(first, time.time, {"video": 30}, {}, kill_after=4)
    first.connection.close()
    settle(channel, name, 197)
    settle(channel, parked, 4)

    second = drain.RabbitBroker(url, name, parked)
    report = drain.run(second, time.time, {"video": 30}, {})
    second.close()
    assert (report["held"], report["parked"], report["kept"]) == (197, 97, 100)
    settle(channel, name, 100)
    assert read_all(channel, name) == [(f"live{i}", f"body {i}") for i in range(1, JOBS, 2)]
    ids = [i for i, _ in read_all(channel, parked)]
    assert len(ids) == 101 and set(ids) == {f"dead{i}" for i in range(0, JOBS, 2)}


def test_the_script_itself(queues):
    url, name, parked, channel = queues
    base = [sys.executable, drain.__file__, "--amqp-url", url, "--queue", name, "--park", parked]

    def call(*extra):
        out = subprocess.run([*base, *extra], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        return drain.json.loads(out.stdout)

    assert call("--dry-run")["parked"] == 0
    settle(channel, name, JOBS)
    assert call()["parked"] == 100
    settle(channel, name, 100)
    assert call("--undo") == {"restored": 100, "copies_dropped": 0}
    settle(channel, name, JOBS)


def test_a_long_running_drain_does_not_hit_the_delivery_limit(queues):
    # RabbitMQ 4.0 to 4.2 delete a quorum queue's message that was given back more than 20 times.
    url, name, parked, channel = queues
    broker = drain.RabbitBroker(url, name, parked)
    reports = []
    for _ in range(45):
        reports.append(drain.run(broker, time.time, {"video": 30}, {}, margin=10))
        settle(channel, name, 100)
    broker.close()
    assert (reports[0]["parked"], sum(r["parked"] for r in reports)) == (100, 100)
    assert sorted(read_all(channel, name)) == sorted((f"live{i}", f"body {i}") for i in range(1, JOBS, 2))
