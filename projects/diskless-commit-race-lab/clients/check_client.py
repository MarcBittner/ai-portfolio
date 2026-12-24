"""Writes and reads with librdkafka, the C library behind many Kafka clients, against running engines.

pip install confluent-kafka, then: python clients/check_client.py 127.0.0.1:9092,127.0.0.1:9093
"""

import sys
import time

from confluent_kafka import Consumer, Producer, TopicPartition

servers = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:9092"
run = f"{time.time():.0f}"
wanted = [f"{run}-{i}" for i in range(5000)]
acknowledged, errors = [], []


def told(error, message):
    (errors if error else acknowledged).append(error or message.offset())


producer = Producer({"bootstrap.servers": servers, "enable.idempotence": True})
for i, value in enumerate(wanted):
    producer.produce("orders", value=value, partition=i % 2, on_delivery=told)
    producer.poll(0)
left = producer.flush(20)

parts = [TopicPartition("orders", p, 0) for p in (0, 1)]
consumer = Consumer(
    {
        "bootstrap.servers": servers,
        "group.id": "check",
        "enable.auto.commit": False,
        "check.crcs": True,
    }
)
consumer.assign(parts)
seen = {0: [], 1: []}
until = time.time() + 20
while sum(map(len, seen.values())) < len(wanted) and time.time() < until:
    for m in consumer.consume(500, 0.5):
        if not m.error() and m.value().decode().startswith(run):
            seen[m.partition()].append(m.value().decode())
consumer.close()

ok = not errors and left == 0 and all(seen[p] == wanted[p::2] for p in (0, 1))
print(
    f"{len(acknowledged)} acknowledged, {len(errors)} errors, {sum(map(len, seen.values()))} read back, {'in order' if ok else 'NOT as sent'}"
)
sys.exit(not ok)
