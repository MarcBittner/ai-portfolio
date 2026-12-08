"""Synthetic bare-metal fleet and its bring-up history. Seeded: the same seed gives the same fleet.

Five problems are planted at seed-dependent places; `Fleet.key` is the answer key the eval scores against.
"""

import random
from dataclasses import dataclass, field

STAGES = ["discover", "bmc_validate", "pxe", "image", "burnin"]
BASE_MIN = {"discover": 2, "bmc_validate": 3, "pxe": 6, "image": 18}
BURNIN_MIN = {"standard": 90, "full-memtest": 330}
FAIL_MIN = 10
REQUIRED_BMC = "7.00.00"
GOOD_BMC, OLD_BMC = "7.10.22", "6.10.30"
GOOD_IMAGE, BAD_IMAGE = "ubuntu-gpu-2024.11.2", "ubuntu-gpu-2024.11.3"
NOISE = [("pxe", "DHCP_TIMEOUT"), ("bmc_validate", "REDFISH_TIMEOUT")]


@dataclass
class Server:
    id: str
    rack: str
    cls: str
    bmc_fw: str = GOOD_BMC
    image: str = GOOD_IMAGE
    burnin_profile: str = "standard"
    attempts: list[dict] = field(default_factory=list)

    @property
    def state(self) -> str:
        last = self.attempts[-1]
        return "ready" if last["error"] is None else "stuck"


@dataclass
class Fleet:
    seed: int
    servers: list[Server]
    key: list[dict]

    def by_id(self, sid: str) -> Server:
        return next(s for s in self.servers if s.id == sid)


def _attempt(s: Server, n: int, stage: str | None, error: str | None, rng: random.Random) -> dict:
    mins = {}
    for st in STAGES:
        if stage is not None and STAGES.index(st) > STAGES.index(stage):
            break
        if st == stage:
            mins[st] = FAIL_MIN
        elif st == "burnin":
            mins[st] = BURNIN_MIN[s.burnin_profile] + rng.randint(0, 6)
        else:
            mins[st] = BASE_MIN[st] + rng.randint(0, 2)
    return {"n": n, "stage": stage, "error": error, "minutes": mins}


def _run(s: Server, fails: list[tuple[str, str]], rng: random.Random, stuck: bool = False) -> None:
    for i, (stage, err) in enumerate(fails, 1):
        s.attempts.append(_attempt(s, i, stage, err, rng))
    if not stuck:
        s.attempts.append(_attempt(s, len(fails) + 1, None, None, rng))


def generate(seed: int = 7, problems: bool = True) -> Fleet:
    rng = random.Random(seed)
    racks = [f"r{i:02d}" for i in range(1, 7)]
    gpu_racks = set(rng.sample(racks, 3))
    servers = [Server(f"{r}-s{n:02d}", r, "gpu-8x" if r in gpu_racks else "cpu-1u")
               for r in racks for n in range(1, 9)]
    for s in servers:
        if s.cls == "gpu-8x" and problems:
            s.burnin_profile = "full-memtest"
    by_rack = {r: [s for s in servers if s.rack == r] for r in racks}
    key: list[dict] = []
    used: set[str] = set()
    fails: dict[str, list[tuple[str, str]]] = {}
    stuck: set[str] = set()

    if problems:
        p2 = rng.choice(racks)
        for s in by_rack[p2]:
            fails[s.id] = [("pxe", "DHCP_TIMEOUT")] * 3
            stuck.add(s.id)
            used.add(s.id)
        key.append({"error": "DHCP_TIMEOUT", "attr": "rack", "value": p2, "action": "push_provisioning_vlan",
                    "servers": sorted(s.id for s in by_rack[p2])})
        others = [r for r in racks if r != p2]

        def spread(attr_set) -> list[Server]:
            picked = []
            for r in rng.sample(others, 3):
                pool = [s for s in by_rack[r] if s.id not in used]
                for s in rng.sample(pool, 2):
                    used.add(s.id)
                    attr_set(s)
                    picked.append(s)
            return picked

        old = spread(lambda s: setattr(s, "bmc_fw", OLD_BMC))
        for s in old:
            fails[s.id] = [("bmc_validate", "REDFISH_SCHEMA_MISMATCH")] * 3
            stuck.add(s.id)
        key.append({"error": "REDFISH_SCHEMA_MISMATCH", "attr": "bmc_fw", "value": OLD_BMC,
                    "action": "rolling_bmc_update", "servers": sorted(s.id for s in old)})

        bad = spread(lambda s: setattr(s, "image", BAD_IMAGE))
        for s in bad:
            fails[s.id] = [("image", "IMAGE_CHECKSUM_MISMATCH")] * 2
        key.append({"error": "IMAGE_CHECKSUM_MISMATCH", "attr": "image", "value": BAD_IMAGE,
                    "action": "pin_image", "servers": sorted(s.id for s in bad)})

        pool = [s for s in servers if s.id not in used]
        ecc = rng.choice(pool)
        used.add(ecc.id)
        fails[ecc.id] = [("burnin", "ECC_UNCORRECTABLE")] * 4
        stuck.add(ecc.id)
        key.append({"error": "ECC_UNCORRECTABLE", "attr": "server", "value": ecc.id,
                    "action": "quarantine_and_rma", "servers": [ecc.id]})

        key.append({"error": "SLOW_BURNIN", "attr": "burnin_profile", "value": "full-memtest",
                    "action": "change_burnin_profile",
                    "servers": sorted(s.id for s in servers if s.burnin_profile == "full-memtest")})

    free = [s for s in servers if s.id not in used and s.id not in fails]
    for s in rng.sample(free, 4):
        stage, err = rng.choice(NOISE)
        fails[s.id] = [(stage, err)]
    for s in servers:
        _run(s, fails.get(s.id, []), rng, stuck=s.id in stuck)
    return Fleet(seed, servers, key)
