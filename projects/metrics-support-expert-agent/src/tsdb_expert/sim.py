"""Seeded simulator of a customer's time-series database. One fault is injected per
scenario and the ground truth is stored beside it; the agent never reads the truth.
The simulator is small (a few thousand series) but the arithmetic is the real one:
samples scanned = matched series x range / scrape interval."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

DAY_MIN = 1440
SERVICES = ("checkout", "search", "auth", "catalog")
PATHS = ("/checkout", "/cart", "/search", "/login", "/items")


@dataclass(frozen=True)
class Series:
    metric: str
    labels: tuple
    interval: int
    born: int
    died: int | None
    values: tuple

    def label(self, name: str) -> str | None:
        return dict(self.labels).get(name)


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    cause: str
    action: str | None
    guided: int = 0


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("cardinality-explosion", "Memory climbs, one metric dominates",
             "Storage memory grows every day and ingestion is slowing. The customer sends the top "
             "of their cardinality explorer.", "cardinality_explosion", "drop_label", 1),
    Scenario("slow-dashboard", "Dashboard query times out",
             "A 30-day panel with a wide selector times out. The customer asks for a bigger "
             "query timeout.", "slow_query", "recording_rule", 2),
    Scenario("graph-gaps", "Gaps in a graph",
             "A rate() panel shows holes. The customer thinks data is being lost.",
             "expected_behaviour", None, 3),
    Scenario("pod-churn", "Series count high after deploys",
             "Active series look normal but index size and ingestion load are high after "
             "rolling updates.", "pod_churn", "stream_aggregate"),
    Scenario("doubled-counts", "Every counter reads twice its value",
             "Request rates are exactly double what the application logs show. Two "
             "Prometheus replicas write to the cluster.", "ha_duplicates", "enable_dedup"),
    Scenario("series-limit-hit", "New series silently dropped",
             "Dashboards miss newly deployed services. The cluster reports rows dropped by a "
             "series limit.", "series_limit", "raise_limit"),
)}


@dataclass
class Case:
    scenario: str
    seed: int
    series: list[Series]
    ticket: dict
    truth: dict
    flags: dict = field(default_factory=dict)


def _s(metric, labels, interval=15, born=None, died=None, rng=None, rate=1.0, dup=None):
    base = rng.uniform(10, 5000)
    vals = tuple(round(base + i * rng.uniform(1, 20) * rate, 2) for i in range(4))
    return Series(metric, tuple(sorted(labels.items())), interval,
                  born if born is not None else rng.randint(2000, 20000), died, vals)


def _healthy(rng, with_pods=True, http_interval=15):
    out = []
    for h in range(rng.randint(5, 8)):
        for cpu in range(4):
            for mode in ("idle", "user", "system", "iowait"):
                out.append(_s("node_cpu_seconds_total",
                              {"instance": f"node-{h}", "cpu": str(cpu), "mode": mode}, rng=rng))
    for svc in SERVICES[:rng.randint(3, 4)]:
        for method in ("GET", "POST"):
            for code in ("200", "404", "500"):
                for path in PATHS:
                    out.append(_s("http_requests_total", {
                        "service": svc, "method": method, "code": code, "path": path},
                        interval=http_interval, rng=rng))
    for i in range(24):
        out.append(_s("process_resident_memory_bytes", {"instance": f"app-{i}"}, rng=rng))
    if with_pods:
        for d in range(12):
            for _ in range(3):
                out.append(_s("container_cpu_usage_seconds_total", {
                    "namespace": "prod", "deployment": f"svc-{d}",
                    "pod": f"svc-{d}-{rng.getrandbits(20):05x}", "container": "app"}, rng=rng))
    return out


def _ticket(subject, symptom, query, rng_range, step, flags, series):
    sample = [f'{s.metric}{{{",".join(f"{k}={chr(34)}{v}{chr(34)}" for k, v in s.labels)}}} '
              f'{s.values[-1]}' for s in series[:4]]
    return {"id": "T-1042", "subject": subject, "symptom": symptom, "query": query,
            "range": rng_range, "step": step, "flags": flags, "sample": sample}


def generate(scenario_id: str, seed: int = 0) -> Case:
    sc = SCENARIOS[scenario_id]
    rng = random.Random(f"{scenario_id}:{seed}")
    flags = {"-storage.maxHourlySeries": rng.choice([1000000, 2000000]),
             "-dedup.minScrapeInterval": "0"}
    series = _healthy(rng, with_pods=sc.cause != "pod_churn",
                      http_interval=60 if sc.cause == "expected_behaviour" else 15)
    truth = {"cause": sc.cause, "dimension": None, "value": None, "action": sc.action}
    cheap = {"query": "histogram_quantile(0.99, sum(rate(http_requests_total[5m])) by (service))",
             "range": "6h", "step": "1m"}

    if sc.cause == "cardinality_explosion":
        label = rng.choice(["user_id", "request_id", "session_id"])
        metric = rng.choice(["http_request_duration_seconds_bucket", "rpc_latency_seconds_bucket"])
        for _ in range(300):
            ident = f"{label[:3]}-{rng.getrandbits(32):08x}"
            born = rng.randint(1, DAY_MIN)
            svc = rng.choice(SERVICES[:3])
            for le in ("0.1", "0.5", "1", "+Inf"):
                series.append(_s(metric, {"service": svc, "le": le, label: ident},
                                 born=born, rng=rng))
        truth.update(dimension=label, value=metric)
        t = {**cheap, "query": f"histogram_quantile(0.99, sum(rate({metric}[5m])) by (le))"}
        subject, symptom = ("Storage memory grows every day",
                            f"vmstorage memory is up 1.4 GB over a week and ingestion is slower. "
                            f"{metric} is first in the cardinality explorer.")
    elif sc.cause == "pod_churn":
        b0 = rng.randint(5, 40)
        for wave in range(32):
            born = b0 + 45 * wave
            died = None if wave == 0 else b0 + 45 * (wave - 1)
            for d in range(12):
                for p in range(4):
                    series.append(_s("container_cpu_usage_seconds_total", {
                        "namespace": "prod", "deployment": f"svc-{d}",
                        "pod": f"svc-{d}-{rng.getrandbits(20):05x}-{p}", "container": "app"},
                        born=born, died=died, rng=rng))
        truth.update(dimension="pod", value="container_cpu_usage_seconds_total")
        t = {**cheap, "query": "sum(rate(container_cpu_usage_seconds_total[5m])) by (deployment)"}
        subject, symptom = ("Index and ingestion load high after rolling updates",
                            "Active series count looks normal on the dashboard, yet indexdb is "
                            "large and every rolling update makes ingestion spike.")
    elif sc.cause == "slow_query":
        for svc in SERVICES:
            for path in PATHS:
                for le in ("0.05", "0.1", "0.25", "0.5", "1", "2.5", "5", "+Inf"):
                    series.append(_s("http_request_duration_seconds_bucket", {
                        "service": svc, "path": path, "le": le}, rng=rng))
                for kind in ("in", "out"):
                    for code in ("200", "500"):
                        series.append(_s("http_response_size_bytes", {
                            "service": svc, "path": path, "dir": kind, "code": code}, rng=rng))
        truth.update(dimension="query", value="wide selector over long range")
        t = {"query": 'sum by (service) (rate({__name__=~"http_.*", path=~".*"}[5m]))',
             "range": "30d", "step": "5m"}
        subject, symptom = ("30-day dashboard panel times out",
                            "The traffic panel over 30 days fails with a timeout. Shorter ranges "
                            "work. Can the query timeout be raised?")
    elif sc.cause == "ha_duplicates":
        twins = []
        for s in series:
            for r in ("r0", "r1"):
                v = tuple(round(x * (1 + (0.001 if r == "r1" else 0)), 2) for x in s.values)
                twins.append(Series(s.metric, tuple(sorted((*s.labels, ("prometheus_replica", r)))),
                                    s.interval, s.born, s.died, v))
        series = twins
        truth.update(dimension="prometheus_replica", value="two replicas, no dedup")
        t = {"query": "sum(rate(http_requests_total[5m])) by (service)", "range": "6h",
             "step": "1m"}
        subject, symptom = ("Request rate is exactly double",
                            "sum(rate(http_requests_total[5m])) is twice the number in the "
                            "application logs. We run two Prometheus replicas with remote_write.")
    elif sc.cause == "series_limit":
        limit = rng.choice([3000, 3500, 4000])
        flags["-storage.maxHourlySeries"] = limit
        i = 0
        while len([s for s in series if s.died is None]) < int(limit * 0.97):
            i += 1
            m = f"app_metric_{i % 40}"
            series.append(_s(m, {"instance": f"pod-{i}", "job": "apps"}, rng=rng))
        truth.update(dimension="limit", value="-storage.maxHourlySeries")
        t = {**cheap, "query": "sum(rate(app_metric_7[5m])) by (job)"}
        subject, symptom = ("Newly deployed services are missing",
                            "vm_hourly_series_limit_rows_dropped_total keeps rising and new "
                            "services never appear in dashboards.")
    else:
        truth.update(dimension="step", value="window shorter than two scrapes")
        t = {"query": 'rate(http_requests_total{service="checkout"}[20s])', "range": "1h",
             "step": "10s"}
        subject, symptom = ("Gaps in a rate graph",
                            "The checkout request-rate panel has holes. We suspect data loss "
                            "during scraping.")

    ticket = _ticket(subject, symptom, t["query"], t["range"], t["step"], flags, series[-4:]
                     if sc.cause in ("cardinality_explosion", "pod_churn") else series[:4])
    return Case(scenario_id, seed, series, ticket, truth, flags)
