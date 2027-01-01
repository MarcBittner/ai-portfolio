"""Rolls three real Kafka brokers off their nodes and records what happened.

Real: Kafka, its replication, the kube-apiserver, the disruption controller, the Eviction API and gate.sh.
Played by this script: the kubelet, the StatefulSet controller and the three EKS node group updates, which
start together. EKS's own waits are shortened, so its 15 minute limit is not part of the measurement.

python lab/measure_roll.py --kafka DIR --envtest DIR --kcm FILE --work DIR --mode ready|gate --out FILE
"""
import argparse
import json
import os
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

from confluent_kafka import KafkaException, Producer
from confluent_kafka.admin import (
    AdminClient,
    AlterConfigOpType,
    ConfigEntry,
    ConfigResource,
    NewTopic,
    ResourceType,
)
from real_cluster import Kafka, Kube, create_pod, fill, mark_ready, port_open, wait_for

N, PARTS, SETTLE_S, VOLUME_S = 3, 12, 1.0, 2.0
WRITE_MBPS, THROTTLE_MBPS = 3.0, 4.5


class Lab:
    def __init__(self, a):
        base = 21000 if a.mode == "ready" else 22000
        self.a, self.t0 = a, 0.0
        self.kafka = Kafka(a.kafka, a.work / f"kafka-{a.mode}", N, base)
        self.kube = Kube(a.envtest, a.kcm, a.work / f"kube-{a.mode}", base + 200)
        self.down: dict[int, float] = {}
        self.ready: dict[int, float] = {}
        self.stopped: dict[int, float] = {}
        self.samples: list[tuple[float, int, int, tuple[int, ...]]] = []  # time, refused, no leader, who is behind
        self.errors: dict[str, int] = {}
        self.sent = self.acked = 0
        self.halt = threading.Event()

    def now(self) -> float:
        return time.time() - self.t0

    def prepare(self):
        starters = [threading.Thread(target=self.kafka.start_all), threading.Thread(target=self.kube.start)]
        for s in starters:
            s.start()
        for s in starters:
            s.join()
        self.uid = fill(self.kube, {i: f"old-{i}" for i in range(N)}, {i: f"kafka-{i}" for i in range(N)})
        for i in range(N):
            self.kube.must("POST", "/api/v1/nodes", {"apiVersion": "v1", "kind": "Node", "metadata": {"name": f"new-{i}"}})
        self.admin = AdminClient({"bootstrap.servers": self.kafka.bootstrap, "log_level": 0})
        config = {"min.insync.replicas": "2", "follower.replication.throttled.replicas": "*"}
        self.admin.create_topics([NewTopic("events", PARTS, 3, config=config)])["events"].result(30)
        for i in range(N):
            entry = ConfigEntry("follower.replication.throttled.rate", str(int(THROTTLE_MBPS * 1e6)),
                                incremental_operation=AlterConfigOpType.SET)
            for f in self.admin.incremental_alter_configs(
                    [ConfigResource(ResourceType.BROKER, str(i), incremental_configs=[entry])]).values():
                f.result(10)
        wait_for(lambda: self.pdb()["status"].get("disruptionsAllowed") == 1, 30, "budget was not computed")

    def pdb(self) -> dict:
        return self.kube.must("GET", "/apis/policy/v1/namespaces/kafka/poddisruptionbudgets/kafka")

    def produce(self):
        """Steady acks=all writes. A refused write is counted once and not retried."""
        p = Producer({"bootstrap.servers": self.kafka.bootstrap, "acks": "all", "retries": 0, "linger.ms": 5,
                      "message.timeout.ms": 15000, "log_level": 0, "queue.buffering.max.kbytes": 65536})
        body, size = random.Random(1).randbytes(10_000), 10_000

        def done(err, _msg):
            if err:
                self.errors[err.name()] = self.errors.get(err.name(), 0) + 1
            else:
                self.acked += 1
        start, sent = time.time(), 0
        while not self.halt.is_set():
            due = int((time.time() - start) * WRITE_MBPS * 1e6 / size)
            while sent < due:
                p.produce("events", body, partition=sent % PARTS, on_delivery=done)
                sent += 1
            p.poll(0.01)
        p.flush(5)
        self.sent = sent

    def watch(self):
        while not self.halt.is_set():
            try:
                parts = self.admin.list_topics("events", timeout=2).topics["events"].partitions.values()
            except KafkaException:  # that broker is going away; the next sample asks another one
                continue
            behind = tuple(i for i in range(N) if any(i not in p.isrs for p in parts))
            self.samples.append((self.now(), sum(len(p.isrs) < 2 for p in parts), sum(p.leader < 0 for p in parts), behind))
            time.sleep(0.15)

    def move(self, i: int):
        """What kubelet, StatefulSet controller and volume attachment do after an eviction."""
        self.kafka.stop(i)
        self.stopped[i] = self.now()
        self.kube.must("DELETE", f"/api/v1/namespaces/kafka/pods/kafka-{i}", {"gracePeriodSeconds": 0})
        time.sleep(VOLUME_S)
        create_pod(self.kube, i, f"new-{i}", self.uid, ready=False)
        self.kafka.start(i)
        wait_for(lambda: self.kafka.started(i, 2) and port_open(self.kafka.base + i), 60, f"broker {i} did not return")
        mark_ready(self.kube, i)
        self.ready[i] = self.now()

    def update_group(self, i: int):
        """One EKS update of a one-node group: evict until the budget lets the pod go."""
        path = f"/api/v1/namespaces/kafka/pods/kafka-{i}/eviction"
        body = {"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": f"kafka-{i}", "namespace": "kafka"}}
        while True:
            code, out = self.kube.call("POST", path, body)
            if code < 300:
                break
            if code != 429:
                raise RuntimeError(out)
            time.sleep(0.1)
        self.down[i] = self.now()
        self.move(i)
        time.sleep(SETTLE_S)

    def gate(self, stop: Path) -> subprocess.Popen:
        env = {**os.environ, "BOOTSTRAP": self.kafka.bootstrap, "POLL": "0.3", "KUBECONFIG": str(self.kube.kubeconfig),
               "PATH": f"{self.kafka.home}/bin:{self.a.envtest}:{os.environ['PATH']}",
               "KAFKA_HEAP_OPTS": "-Xmx128m", "JAVA_TOOL_OPTIONS": ""}
        script = Path(__file__).parents[1] / "src/noderoll/gate.sh"
        log = open(self.a.work / "gate.log", "w")  # noqa: SIM115
        return subprocess.Popen(["bash", script, "hold", "--", "sh", "-c", f"until [ -e {stop} ]; do sleep 0.2; done"],
                                env=env, stderr=log)

    def run(self) -> dict:
        self.prepare()
        threads = [threading.Thread(target=self.produce), threading.Thread(target=self.watch)]
        for t in threads:
            t.start()
        time.sleep(4)
        stop, gate = self.a.work / "roll-done", None
        stop.unlink(missing_ok=True)
        if self.a.mode == "gate":
            gate = self.gate(stop)
            wait_for(lambda: "minAvailable" in self.pdb()["spec"], 20, "gate did not close the budget")
        self.t0 = time.time()
        self.samples.clear()
        self.errors.clear()
        groups = [threading.Thread(target=self.update_group, args=(i,)) for i in range(N)]
        for g in groups:
            g.start()
        for g in groups:
            g.join(150)
        wait_for(lambda: not self.samples[-1][3] and self.samples[-1][0] > max(self.ready.values()), 90, "never in sync")
        end = self.samples[-1][0]
        stop.touch()
        code = gate.wait(60) if gate else None
        self.halt.set()
        for t in threads:
            t.join()
        return self.report(end, code)

    def report(self, end: float, gate_exit: int | None) -> dict:
        pairs = list(zip(self.samples, self.samples[1:], strict=False))
        brokers = []
        for i in sorted(self.down, key=self.down.get):
            sync = next(t for t, _, _, behind in self.samples if t > self.ready[i] and i not in behind)
            brokers.append({"id": i, "evicted": self.down[i], "stopped": self.stopped[i], "ready": self.ready[i], "in_sync": sync})
        return {
            "mode": self.a.mode, "partitions": PARTS, "write_mbps": WRITE_MBPS, "settle_s": SETTLE_S,
            "brokers": [{k: round(v, 1) for k, v in b.items()} for b in brokers],
            "any_partition_refusing_s": round(sum(u[0] - t[0] for t, u in pairs if t[1]), 1),
            "average_partition_refusing_s": round(sum((u[0] - t[0]) * t[1] for t, u in pairs) / PARTS, 1),
            "any_partition_without_leader_s": round(sum(u[0] - t[0] for t, u in pairs if t[2]), 1),
            "in_sync_at_s": round(end, 1), "write_errors": self.errors, "acked_writes": self.acked,
            "gate_exit": gate_exit, "budget_after": self.pdb()["spec"].get("maxUnavailable"),
        }

    def close(self):
        self.halt.set()
        self.kafka.kill_all()
        self.kube.kill_all()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("kafka", "envtest", "kcm", "work", "out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--mode", choices=["ready", "gate"], required=True)
    a = p.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    lab = Lab(a)
    try:
        out = json.dumps(lab.run(), indent=1)
    finally:
        lab.close()
    a.out.write_text(out + "\n")
    print(out, file=sys.stderr)


if __name__ == "__main__":
    main()
