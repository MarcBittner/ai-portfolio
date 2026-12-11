"""Deterministic simulation of a cloud control plane for in-home health sensors on care-community networks."""
import random
from dataclasses import dataclass, field

REGIONS = ["oak-hollow", "bayview", "cedar-ridge", "maple-court", "lakeside"]
LINKS = {"good": (20, 0.0), "thin": (3, 0.0), "flaky": (2, 0.35)}
FW_MIN = {"rotate_access_policy": "2.1", "refresh_metadata_schema": "2.3", "set_capture_profile": "2.0"}
CAUSES = {
    "ttl_expired": "Command outlived its validity window while the device was unreachable",
    "firmware_too_old": "Device firmware is older than the command requires",
    "token_expired": "Device credential expired while offline; session refused until refreshed",
    "link_dropped_mid_batch": "Link dropped after the device ran the command but before the ack reached the cloud",
}


def _ver(s: str) -> tuple[int, ...]:
    return tuple(int(x) for x in s.split("."))


@dataclass
class Device:
    id: str
    region: str
    link: str
    fw: str
    online: bool = False
    token_ok: bool = True
    applied: dict = field(default_factory=dict)
    queue: list = field(default_factory=list)
    meta_local: int = 0
    meta_synced: int = 0
    last_seen: int = 0


class World:
    def __init__(self, seed: int = 7, n: int = 120, dedupe: bool = True):
        self.seed, self.dedupe = seed, dedupe
        self.rng = random.Random(seed)
        self.t = 0
        self.cut: set[str] = set()
        self.cmds: dict[str, dict] = {}
        self.dead: list[dict] = []
        self.double_applied = 0
        self.dupes_suppressed = 0
        self.meta_cloud: dict[str, int] = {}
        self.replayed = 0
        self.converge: list[int] = []
        self.devices = []
        for i in range(n):
            link = self.rng.choices(list(LINKS), [5, 3, 2])[0]
            fw = self.rng.choices(["2.0", "2.1", "2.3", "2.4"], [1, 2, 4, 3])[0]
            d = Device(f"seat-{i:03d}", REGIONS[i % len(REGIONS)], link, fw)
            d.token_ok = self.rng.random() > 0.08
            self.devices.append(d)

    def _p_online(self, d: Device) -> float:
        return {"good": 0.9, "thin": 0.5, "flaky": 0.35}[d.link]

    def command(self, kind: str, target: str, ttl: int) -> dict:
        cid = f"cmd-{len(self.cmds) + 1:03d}"
        targets = [d for d in self.devices if target in ("all", d.region)]
        c = {"id": cid, "kind": kind, "target": target, "created": self.t, "ttl": ttl, "devices": len(targets),
             "acked": 0, "rejected": 0, "first_ack": None, "last_ack": None}
        self.cmds[cid] = c
        for d in targets:
            d.queue.append(cid)
        return c

    def _fail(self, d: Device, cid: str, cause: str) -> None:
        self.dead.append({"cmd": cid, "device": d.id, "region": d.region, "cause": cause, "tick": self.t})
        self.cmds[cid]["rejected"] += 1

    def _ack(self, d: Device, cid: str) -> None:
        c = self.cmds[cid]
        c["acked"] += 1
        c["first_ack"] = self.t if c["first_ack"] is None else c["first_ack"]
        c["last_ack"] = self.t
        self.converge.append(self.t - c["created"])

    def _session(self, d: Device) -> None:
        d.last_seen = self.t
        if d.meta_local > d.meta_synced:
            self.meta_cloud[d.id] = d.meta_local
            self.replayed += d.meta_local - d.meta_synced
            d.meta_synced = d.meta_local
        if not d.token_ok:
            self.dead.append({"cmd": "-", "device": d.id, "region": d.region, "cause": "token_expired", "tick": self.t})
            d.token_ok = True
            return
        batch, drop_p = LINKS[d.link]
        for cid in list(d.queue)[:batch]:
            c = self.cmds[cid]
            if self.t - c["created"] > c["ttl"]:
                d.queue.remove(cid)
                self._fail(d, cid, "ttl_expired")
                continue
            if _ver(d.fw) < _ver(FW_MIN[c["kind"]]):
                d.queue.remove(cid)
                self._fail(d, cid, "firmware_too_old")
                continue
            if cid in d.applied:
                if self.dedupe:
                    self.dupes_suppressed += 1
                else:
                    d.applied[cid] += 1
                    self.double_applied += 1
                d.queue.remove(cid)
                self._ack(d, cid)
                continue
            d.applied[cid] = 1
            if self.rng.random() < drop_p:
                self.dead.append({"cmd": cid, "device": d.id, "region": d.region,
                                  "cause": "link_dropped_mid_batch", "tick": self.t})
                d.online = False
                return
            d.queue.remove(cid)
            self._ack(d, cid)

    def tick(self) -> None:
        self.t += 1
        for d in self.devices:
            d.online = d.region not in self.cut and self.rng.random() < self._p_online(d)
            if self.rng.random() < 0.15:
                d.meta_local += 1
            if d.online:
                self._session(d)

    def summary(self) -> dict:
        by: dict[str, dict] = {}
        for f in self.dead:
            g = by.setdefault(f["cause"], {"cause": f["cause"], "meaning": CAUSES[f["cause"]], "events": 0,
                                           "devices": set(), "regions": set()})
            g["events"] += 1
            g["devices"].add(f["device"])
            g["regions"].add(f["region"])
        groups = sorted(({**g, "devices": len(g["devices"]), "regions": sorted(g["regions"])} for g in by.values()),
                        key=lambda g: -g["events"])
        conv = sorted(self.converge)
        return {
            "tick": self.t, "dedupe": self.dedupe, "cut_regions": sorted(self.cut),
            "devices": len(self.devices), "online": sum(d.online for d in self.devices),
            "queued_commands": sum(len(d.queue) for d in self.devices),
            "devices_with_backlog": sum(bool(d.queue) for d in self.devices),
            "acked": sum(c["acked"] for c in self.cmds.values()),
            "double_applied": self.double_applied, "duplicates_suppressed": self.dupes_suppressed,
            "metadata_events_replayed": self.replayed,
            "metadata_lag": sum(d.meta_local - d.meta_synced for d in self.devices),
            "p50_ticks_to_ack": conv[len(conv) // 2] if conv else None,
            "p95_ticks_to_ack": conv[int(len(conv) * 0.95)] if conv else None,
            "commands": list(self.cmds.values()),
            "failure_groups": groups,
            "regions": [{"region": r, "devices": sum(d.region == r for d in self.devices),
                         "online": sum(d.online for d in self.devices if d.region == r),
                         "backlog": sum(len(d.queue) for d in self.devices if d.region == r),
                         "cut": r in self.cut} for r in REGIONS],
        }
