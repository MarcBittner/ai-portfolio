"""The model's main claim on a real RabbitMQ: the loaded pool stays stuck, and the running drain frees it.

Four workers with 0.1 s jobs, callers who wait 1 s and send three attempts, 30 callers a second (75% load),
and 400 dead jobs already in the queue.
"""

import os
import queue as local
import threading
import time
import uuid

import pytest

from stuckqueue import drain

URL = os.environ.get("TEST_AMQP_URL", "").split(",")[0]
pytestmark = pytest.mark.skipif(not URL, reason="TEST_AMQP_URL is not set")

JOB_S, PATIENCE_S, ATTEMPTS, WORKERS, RATE, RUN_S = 0.1, 1.0, 3, 4, 30, 9.0


def served_at_the_end(every: float | None) -> float:
    import pika

    name = f"t.{uuid.uuid4().hex[:8]}"

    def open_channel():
        connection = pika.BlockingConnection(pika.URLParameters(URL))
        return connection, connection.channel()

    main, channel = open_channel()
    channel.queue_declare(name, durable=True)

    def submit(key, attempt, deadline):
        headers = {"x-job-key": key, "x-attempt": attempt, "x-deadline": deadline, "x-model": "m", "x-reply": "sync"}
        channel.basic_publish("", name, b"", pika.BasicProperties(headers=headers, message_id=f"{key}:{attempt}"))

    for i in range(400):
        submit(f"old{i}", 3, time.time() - 1)
    stop, answers = threading.Event(), local.Queue()

    def worker():
        connection, ch = open_channel()
        while not stop.is_set():
            method, properties, _ = ch.basic_get(name)
            if method is None:
                time.sleep(0.005)
                continue
            time.sleep(JOB_S)
            ch.basic_ack(method.delivery_tag)
            if time.time() <= properties.headers["x-deadline"]:
                answers.put(properties.headers["x-job-key"])
        connection.close()

    def drainer():
        broker = drain.RabbitBroker(URL, name, f"{name}.parked")
        while not stop.is_set():
            drain.run(broker, time.time, {"m": JOB_S}, {}, margin=every)
            broker.sleep(every)
        broker.close()

    threads = [threading.Thread(target=worker) for _ in range(WORKERS)]
    if every:
        threads.append(threading.Thread(target=drainer))
    for t in threads:
        t.start()

    start, sent = time.time(), 0
    waiting: dict[str, tuple[int, float]] = {}
    result: dict[str, bool] = {}
    # Callers of the last stretch need time for all their attempts.
    settle_s = ATTEMPTS * PATIENCE_S
    while (now := time.time()) < start + RUN_S + settle_s:
        while sent < min(now - start, RUN_S) * RATE:
            key = f"c{sent}"
            waiting[key] = (1, now + PATIENCE_S)
            submit(key, 1, now + PATIENCE_S)
            sent += 1
        while not answers.empty():
            key = answers.get()
            if waiting.pop(key, None):
                result[key] = True
        for key, (attempt, deadline) in list(waiting.items()):
            if now > deadline + 0.05:
                if attempt == ATTEMPTS:
                    del waiting[key]
                    result[key] = False
                else:
                    waiting[key] = (attempt + 1, now + PATIENCE_S)
                    submit(key, attempt + 1, now + PATIENCE_S)
        time.sleep(0.005)
    stop.set()
    for t in threads:
        t.join(10)
    channel.queue_delete(name)
    channel.queue_delete(f"{name}.parked")
    main.close()
    last = [result.get(f"c{i}", False) for i in range(sent - 3 * RATE, sent)]
    return sum(last) / len(last)


def test_stuck_without_the_drain_and_served_with_it():
    shares = {}
    runs = [threading.Thread(target=lambda e=e: shares.update({e: served_at_the_end(e)})) for e in (None, 0.3)]
    for r in runs:
        r.start()
    for r in runs:
        r.join()
    assert shares[None] < 0.1
    assert shares[0.3] > 0.9
