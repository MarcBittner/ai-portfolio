"""Writes the sample cluster files from a real six-broker Kafka and a real API server.

python lab/make_samples.py --kafka DIR --envtest DIR --kcm FILE --work DIR --out src/noderoll/samples
"""
import argparse
import concurrent.futures as cf
import json
import time
from pathlib import Path

from real_cluster import ZONES, Kafka, Kube, fill

# topic: partitions, copies, settings, MB/s
TOPICS = {
    "meter.events.raw": (48, 3, {}, 78.0),
    "meter.events.enriched": (48, 3, {}, 54.0),
    "ledger.entries": (24, 3, {}, 9.0),
    "accounts.cdc": (12, 3, {"cleanup.policy": "compact"}, 2.5),
    "rates.changed": (6, 3, {"cleanup.policy": "compact"}, 0.2),
    "export.jobs": (6, 2, {}, 1.8),
    "audit.log": (12, 3, {"retention.ms": "2592000000"}, 3.0),
    "alerts.out": (6, 3, {}, 0.5),
}


def kafka_part(a) -> tuple[str, str]:
    k = Kafka(a.kafka, a.work / "kafka", 6, 19100)
    try:
        k.start_all()
        from confluent_kafka.admin import AdminClient, NewTopic
        admin = AdminClient({"bootstrap.servers": k.bootstrap})
        new = [NewTopic(t, p, rf, config=c) for t, (p, rf, c, _) in TOPICS.items()]
        new.append(NewTopic("__consumer_offsets", 50, 3, config={"cleanup.policy": "compact"}))
        for f in admin.create_topics(new).values():
            f.result(30)
        time.sleep(2)
        return k.tool("kafka-topics.sh", "--describe")
    finally:
        k.kill_all()


def kube_part(a) -> str:
    kube = Kube(a.envtest, a.kcm, a.work / "kube", 19300)
    try:
        kube.start()
        nodes = {i: f"ip-10-0-{i % 3 + 1}-{20 + 17 * i}.ec2.internal" for i in range(6)}
        fill(kube, nodes, {i: f"kafka-{ZONES[i % 3][-2:]}" for i in range(6)})
        time.sleep(3)
        return kube.kubectl("get", "nodes,pv,pods,pvc,pdb", "-n", "kafka", "-o", "json")
    finally:
        kube.kill_all()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("kafka", "envtest", "kcm", "work", "out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--only", choices=["topics.txt", "cluster.json"])
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    parts = {"topics.txt": kafka_part, "cluster.json": kube_part}
    with cf.ThreadPoolExecutor() as ex:
        jobs = {name: ex.submit(f, a) for name, f in parts.items() if a.only in (None, name)}
        for name, job in jobs.items():
            (a.out / name).write_text(job.result())
    # The shape of Prometheus' /api/v1/query answer. The rates are invented, no load ran here.
    rows = [{"metric": {"topic": t}, "value": [1767225600, str(round(v[3] * 1e6))]} for t, v in TOPICS.items()]
    rows.append({"metric": {"topic": "__consumer_offsets"}, "value": [1767225600, "400000"]})
    (a.out / "rates.json").write_text(json.dumps(
        {"status": "success", "data": {"resultType": "vector", "result": rows}}, indent=1) + "\n")


if __name__ == "__main__":
    main()
