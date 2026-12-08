"""Synthetic Nix build farm and its last 24 hours of builds. Seeded: the same seed gives the same farm.

Five problems are planted at seed-dependent pools, a package and a builder; `Farm.key` is the answer key
the eval scores against.
"""

import random
from dataclasses import dataclass

POOLS = {"x86_64-linux": ("lx", 10), "aarch64-linux": ("la", 6), "aarch64-darwin": ("ma", 5),
         "x86_64-darwin": ("mx", 3)}
PACKAGES = ["openssl", "curl", "zlib", "ripgrep", "ffmpeg", "sqlite", "postgresql", "nodejs", "libarchive",
            "git", "gcc", "llvm", "rustc", "cmake", "ninja", "boost", "protobuf", "grpc", "numpy", "pandas",
            "libxml", "libpng", "libjpeg", "harfbuzz", "freetype", "glib", "systemd", "bash", "coreutils",
            "findutils", "tmux", "neovim", "jq", "yq", "terraform", "kubectl", "helm", "prometheus",
            "grafana", "tailscale"]
FETCH_MIN = 1
BASE_WAIT_MAX = 6
NOISE_ERRORS = ["OOM_KILLED", "TEST_TIMEOUT"]


@dataclass
class Build:
    id: str
    builder: str
    pool: str
    package: str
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


def _mk(i: int, builder: str, pool: str, package: str, rng: random.Random) -> Build:
    hit = rng.random() < 0.88
    return Build(f"b{i:04d}", builder, pool, package, rng.randint(1, BASE_WAIT_MAX),
                 rng.randint(1, 2) if hit else rng.randint(8, 40), hit, None)


def generate(seed: int = 7, problems: bool = True) -> Farm:
    rng = random.Random(seed)
    builders = {f"{pre}-{n:02d}": pool for pool, (pre, size) in POOLS.items() for n in range(1, size + 1)}
    names = list(POOLS)
    cache_pool, queue_pool, disk_pool, healthy = rng.sample(names, 4)
    flap = rng.choice([b for b, p in builders.items() if p == healthy])
    fod_pkg = rng.choice(PACKAGES)
    plain = [p for p in PACKAGES if p != fod_pkg]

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
            x.error, x.hit, x.minutes = "SSH_CONNECTION_RESET", False, rng.randint(3, 12)

        allowed = [b for b, p in builders.items() if p != disk_pool and b != flap]
        fod = []
        for b in rng.sample(allowed, 12):
            x = _mk(len(builds), b, builders[b], fod_pkg, rng)
            x.error, x.hit, x.minutes = "FOD_HASH_MISMATCH", False, rng.randint(2, 4)
            builds.append(x)
            fod.append(x)

        everyone = lambda p: sorted(b for b, q in builders.items() if q == p)  # noqa: E731
        key += [
            {"error": "LOW_CACHE_HIT", "attr": "pool", "value": cache_pool, "action": "restore_cache_push",
             "builders": everyone(cache_pool)},
            {"error": "QUEUE_SATURATION", "attr": "pool", "value": queue_pool, "action": "scale_pool",
             "builders": everyone(queue_pool)},
            {"error": "NO_SPACE_ON_DEVICE", "attr": "pool", "value": disk_pool, "action": "enable_store_gc",
             "builders": everyone(disk_pool)},
            {"error": "FOD_HASH_MISMATCH", "attr": "package", "value": fod_pkg, "action": "repin_source_hash",
             "builders": sorted({x.builder for x in fod})},
            {"error": "SSH_CONNECTION_RESET", "attr": "builder", "value": flap, "action": "drain_and_reprovision",
             "builders": [flap]},
        ]

    quiet = [x for x in builds if x.error is None and not (problems and x.pool in (disk_pool,))
             and not (problems and x.builder == flap)]
    for x in rng.sample(quiet, 8):
        x.error, x.hit, x.minutes = rng.choice(NOISE_ERRORS), False, rng.randint(3, 12)
    return Farm(seed, builders, builds, key)
