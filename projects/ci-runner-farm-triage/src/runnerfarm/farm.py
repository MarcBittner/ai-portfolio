"""Synthetic self-hosted CI runner farm and its last 24 hours of jobs. Seeded: the same seed gives the same farm.

Five problems are planted at seed-dependent pools, a repository and a runner; `Farm.key` is the answer key
the eval scores against.
"""

import random
from dataclasses import dataclass

POOLS = {"docker-build": ("bm", 10), "k8s-test": ("kt", 6), "integration": ("it", 5),
         "deploy": ("dp", 3)}
REPOS = ["web-core", "web-skin", "search-api", "thumbnailer", "parser-service", "auth-service", "job-queue",
         "media-upload", "edit-api", "feed-service", "notifications", "translate-api", "maps-tiles",
         "event-stream", "cache-router", "dns-config", "tls-proxy", "puppet-modules", "deploy-tools",
         "k8s-charts", "base-images", "metrics-exporter", "log-shipper", "db-tools", "backup-agent",
         "queue-worker", "diff-engine", "citation-api", "graph-render", "pdf-export", "mobile-api",
         "rate-limiter", "session-store", "schema-check", "i18n-bundle", "lint-rules", "test-fixtures",
         "release-bot", "status-page", "docs-site"]
FETCH_MIN = 1
BASE_WAIT_MAX = 6
NOISE_ERRORS = ["OOM_KILLED", "TEST_TIMEOUT"]


@dataclass
class Build:
    id: str
    builder: str
    pool: str
    repo: str
    wait: int
    minutes: int
    hit: bool
    error: str | None


@dataclass
class Farm:
    seed: int
    builders: dict[str, str]
    builds: list[Build]
    key: list[dict]

    def pool_builders(self, pool: str) -> list[str]:
        return sorted(b for b, p in self.builders.items() if p == pool)


def _mk(i: int, builder: str, pool: str, repo: str, rng: random.Random) -> Build:
    hit = rng.random() < 0.88
    return Build(f"b{i:04d}", builder, pool, repo, rng.randint(1, BASE_WAIT_MAX),
                 rng.randint(1, 2) if hit else rng.randint(8, 40), hit, None)


def generate(seed: int = 7, problems: bool = True) -> Farm:
    rng = random.Random(seed)
    builders = {f"{pre}-{n:02d}": pool for pool, (pre, size) in POOLS.items() for n in range(1, size + 1)}
    names = list(POOLS)
    cache_pool, queue_pool, disk_pool, healthy = rng.sample(names, 4)
    flap = rng.choice([b for b, p in builders.items() if p == healthy])
    bad_repo = rng.choice(REPOS)
    plain = [p for p in REPOS if p != bad_repo]

    builds: list[Build] = []
    for b, pool in builders.items():
        for _ in range(rng.randint(28, 34)):
            builds.append(_mk(len(builds), b, pool, rng.choice(plain), rng))

    key: list[dict] = []
    if problems:
        def pick(pool: str, frac: float, error: str | None = None, builder: str | None = None):
            grp = [x for x in builds if x.pool == pool and (builder is None or x.builder == builder)]
            return rng.sample(grp, round(frac * len(grp)))

        for x in builds:
            if x.pool == cache_pool:
                x.hit = False
                x.minutes = rng.randint(8, 40)
        for x in pick(cache_pool, 0.1):
            x.hit, x.minutes = True, rng.randint(1, 2)
        for x in builds:
            if x.pool == queue_pool:
                x.wait = rng.randint(22, 75)
        for x in pick(disk_pool, 0.85):
            x.error, x.hit, x.minutes = "NO_SPACE_ON_DEVICE", False, rng.randint(3, 12)
        for x in pick(healthy, 0.7, builder=flap):
            x.error, x.hit, x.minutes = "TLS_HANDSHAKE_FAILED", False, rng.randint(3, 12)

        allowed = [b for b, p in builders.items() if p != disk_pool and b != flap]
        broken = []
        for b in rng.sample(allowed, 12):
            x = _mk(len(builds), b, builders[b], bad_repo, rng)
            x.error, x.hit, x.minutes = "MANIFEST_UNKNOWN", False, rng.randint(2, 4)
            builds.append(x)
            broken.append(x)

        everyone = lambda p: sorted(b for b, q in builders.items() if q == p)  # noqa: E731
        key += [
            {"error": "LOW_CACHE_HIT", "attr": "pool", "value": cache_pool, "action": "restore_layer_cache",
             "builders": everyone(cache_pool)},
            {"error": "QUEUE_SATURATION", "attr": "pool", "value": queue_pool, "action": "add_runners",
             "builders": everyone(queue_pool)},
            {"error": "NO_SPACE_ON_DEVICE", "attr": "pool", "value": disk_pool, "action": "schedule_docker_prune",
             "builders": everyone(disk_pool)},
            {"error": "MANIFEST_UNKNOWN", "attr": "repo", "value": bad_repo, "action": "repin_base_image",
             "builders": sorted({x.builder for x in broken})},
            {"error": "TLS_HANDSHAKE_FAILED", "attr": "builder", "value": flap, "action": "drain_and_rotate_certs",
             "builders": [flap]},
        ]

    quiet = [x for x in builds if x.error is None and not (problems and x.pool in (disk_pool,))
             and not (problems and x.builder == flap)]
    for x in rng.sample(quiet, 8):
        x.error, x.hit, x.minutes = rng.choice(NOISE_ERRORS), False, rng.randint(3, 12)
    return Farm(seed, builders, builds, key)
