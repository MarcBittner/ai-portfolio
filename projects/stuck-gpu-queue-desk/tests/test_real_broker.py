"""The same drain against a real RabbitMQ. Runs when TEST_AMQP_URL is set, as it is in CI."""

import os
import subprocess
import sys
import time
import uuid

import pytest

from stuckqueue import drain

URL = os.environ.get("TEST_AMQP_URL")
JOBS = 200
pytestmark = pytest.mark.skipif(not URL, reason="TEST_AMQP_URL is not set")


@pytest.fixture(params=["classic", "quorum"])
def queues(request):
    import pika

    name = f"t.{uuid.uuid4().hex[:8]}"
    connection = pika.BlockingConnection(pika.URLParameters(URL))
    channel = connection.channel()
    channel.queue_declare(name, durable=True, arguments={"x-queue-type": request.param})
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
    yield name, f"{name}.parked", channel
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
    name, parked, channel = queues
    first = drain.RabbitBroker(URL, name, parked)
    with pytest.raises(drain.Killed):
        drain.run(first, time.time, {"video": 30}, {}, kill_after=4)
    first.connection.close()
    settle(channel, name, 197)
    settle(channel, parked, 4)

    second = drain.RabbitBroker(URL, name, parked)
    report = drain.run(second, time.time, {"video": 30}, {})
    second.close()
    assert (report["held"], report["parked"], report["kept"]) == (197, 97, 100)
    settle(channel, name, 100)
    assert read_all(channel, name) == [(f"live{i}", f"body {i}") for i in range(1, JOBS, 2)]
    ids = [i for i, _ in read_all(channel, parked)]
    assert len(ids) == 101 and set(ids) == {f"dead{i}" for i in range(0, JOBS, 2)}


def test_the_script_itself(queues):
    name, parked, channel = queues
    base = [sys.executable, drain.__file__, "--amqp-url", URL, "--queue", name, "--park", parked]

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
