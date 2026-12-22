"""Invented fleet and a day-by-day rollout simulation. Nothing here talks to a real device."""
import copy
import math
import random
from dataclasses import dataclass, field

from .policy import PLATFORMS, RINGS, load

TODAY = 4
DAILY_UPTAKE = 0.45
REGIONS = [("Americas", 0.5), ("Europe", 0.3), ("Asia Pacific", 0.2)]
SIZES = {
    "macos": [70, 340, 2650, 340],
    "windows": [40, 180, 1100, 180],
    "linux": [20, 80, 350, 50],
    "mobile": [30, 120, 700, 100],
}
RELEASES = {
    "macos": ("macOS", "26.2 security update", "critical",
              "Stops enforcement (the DDM declaration is withdrawn). Updated Macs cannot be downgraded: recovery is erase and re-enrol."),
    "windows": ("Windows 11", "December quality update", "high",
                "Uninstalls the update from the ring through update rings and returns devices to the previous build."),
    "linux": ("Ubuntu", "24.04 kernel security update", "high",
              "Ansible sets the previous kernel as the boot default and reboots the ring."),
    "mobile": ("iOS and Android", "monthly security patch", "medium",
               "Stops enforcement. Phones cannot be downgraded, so app protection stays on until a fixed patch ships."),
}
REVERTIBLE = {"windows", "linux"}
# ring index -> (day opened, share already installed)
START = {
    "macos": {0: (0, 0.99), 1: (2, 0.76)},
    "windows": {0: (0, 1.0), 1: (1, 0.95), 2: (3, 0.45)},
    "linux": {0: (0, 1.0), 1: (1, 1.0), 2: (2, 0.9), 3: (4, 0.3)},
    "mobile": {0: (0, 0.95), 1: (1, 0.9), 2: (3, 0.45)},
}


@dataclass
class Device:
    id: str
    platform: str
    ring: int
    region: str
    reachable: bool
    installed: bool = False
    fault: bool = False
    pinned: bool = False
    encrypted: bool = True
    escrowed: bool = True
    edr: bool = True


@dataclass
class Release:
    platform: str
    opened: dict = field(default_factory=dict)
    stopped: set = field(default_factory=set)
    blocker: dict | None = None
    fixed_day: int | None = None
    exception: dict | None = None


class Refused(Exception):
    pass


class Fleet:
    def __init__(self, seed: int = 11):
        rng = random.Random(seed)
        self.policy = load()
        self.day = TODAY
        self.log: list[str] = []
        self.devices: list[Device] = []
        self.releases = {p: Release(p) for p in PLATFORMS}
        self.index: dict[tuple[str, int], list[Device]] = {}
        for platform in PLATFORMS:
            for ring, size in enumerate(SIZES[platform]):
                offline = set(rng.sample(range(size), round(size * 0.025)))
                for i in range(size):
                    d = Device(
                        id=f"{platform[:3].upper()}-{ring}-{i:04d}", platform=platform, ring=ring,
                        region=rng.choices([r for r, _ in REGIONS], [w for _, w in REGIONS])[0],
                        reachable=i not in offline,
                        encrypted=rng.random() > 0.006, edr=rng.random() > 0.008,
                    )
                    d.escrowed = d.encrypted and rng.random() > 0.012
                    self.devices.append(d)
                    self.index.setdefault((platform, ring), []).append(d)
            for ring, (day, share) in START[platform].items():
                self.releases[platform].opened[ring] = day
                pool = self._ring(platform, ring, reachable=True)
                for d in pool[: round(len(pool) * share)]:
                    d.installed = True
        for d in [d for d in self._ring("macos", 3, reachable=True)][:140]:
            d.pinned = True
        for d in [d for d in self._ring("macos", 1) if d.installed][:31]:
            d.fault = True
        self.releases["macos"].blocker = {
            "title": "VPN client crashes after the update",
            "detail": "31 Macs in the early ring. The client version they run does not support the new build.",
            "fix": "Push the compatible VPN client",
        }

    def _ring(self, platform, ring, reachable=None) -> list[Device]:
        return [d for d in self.index[platform, ring] if reachable is None or d.reachable == reachable]

    def _release(self, platform) -> Release:
        if platform not in self.releases:
            raise Refused("Unknown release.")
        return self.releases[platform]

    def note(self, text):
        self.log.insert(0, f"Day {self.day}: {text}")
        del self.log[30:]

    def current_ring(self, platform) -> int:
        return max(self.releases[platform].opened)

    def gate(self, platform) -> list[dict]:
        rel = self._release(platform)
        ring = self.current_ring(platform)
        g = self.policy["gates"]
        if ring == len(RINGS) - 1:
            return []
        reach = self._ring(platform, ring, reachable=True)
        installed = sum(d.installed for d in reach)
        pct = 100 * installed / max(1, len(reach))
        faults = 100 * sum(d.fault for d in reach) / max(1, installed)
        soak = self.policy["soak_days"][RINGS[ring]]
        age = self.day - rel.opened[ring]
        clean = rel.fixed_day is None or self.day - rel.fixed_day >= g["clean_days_after_fix"]
        checks = [
            ("Soak time", age >= soak, f"{age} of {soak} days"),
            ("Installed on reachable devices", pct >= g["min_installed_pct"], f"{pct:.0f}% (needs {g['min_installed_pct']}%)"),
            ("Devices with a fault after install", faults <= g["max_fault_pct"], f"{faults:.1f}% (limit {g['max_fault_pct']}%)"),
            ("Open compatibility blocker", rel.blocker is None, rel.blocker["title"] if rel.blocker else "none"),
            ("Clean day since the last fix", clean, "yes" if clean else "advance one day"),
            ("Ring is running", ring not in rel.stopped, "stopped" if ring in rel.stopped else "yes"),
        ]
        return [{"name": n, "ok": ok, "value": v} for n, ok, v in checks]

    def promote(self, platform):
        checks = self.gate(platform)
        if not checks:
            raise Refused("The final ring is already open.")
        failed = [c for c in checks if not c["ok"]]
        if failed:
            raise Refused("Not promoted. " + "; ".join(f"{c['name']}: {c['value']}" for c in failed) + ".")
        ring = self.current_ring(platform) + 1
        self.releases[platform].opened[ring] = self.day
        self.note(f"{RELEASES[platform][0]}: opened the {RINGS[ring]} ring.")

    def fix(self, platform):
        rel = self._release(platform)
        if not rel.blocker:
            raise Refused("There is no open blocker on this release.")
        for d in self.devices:
            if d.platform == platform:
                d.fault = False
        rel.blocker, rel.fixed_day = None, self.day
        self.note(f"{RELEASES[platform][0]}: compatible VPN client pushed, faults cleared.")

    def stop(self, platform):
        rel = self._release(platform)
        ring = self.current_ring(platform)
        if ring in rel.stopped:
            raise Refused("This ring is already stopped.")
        rel.stopped.add(ring)
        if platform in REVERTIBLE:
            for d in self._ring(platform, ring):
                d.installed = d.fault = False
        self.note(f"{RELEASES[platform][0]}: rolled back the {RINGS[ring]} ring. {RELEASES[platform][3]}")

    def resume(self, platform):
        rel = self._release(platform)
        ring = self.current_ring(platform)
        if ring not in rel.stopped:
            raise Refused("This ring is not stopped.")
        rel.stopped.discard(ring)
        self.note(f"{RELEASES[platform][0]}: resumed the {RINGS[ring]} ring.")

    def add_exception(self, platform, reason: str, owner: str, days: int, control: str):
        rel = self._release(platform)
        pinned = [d for d in self.devices if d.platform == platform and d.pinned and not d.installed]
        if not pinned:
            raise Refused("No held devices on this release need an exception.")
        limit = self.policy["exceptions"]["max_days"]
        if not (reason.strip() and owner.strip() and control.strip()):
            raise Refused("An exception needs a reason, an owner and a compensating control.")
        if not 1 <= days <= limit:
            raise Refused(f"An exception must expire in 1 to {limit} days.")
        rel.exception = {"devices": len(pinned), "reason": reason.strip()[:200], "owner": owner.strip()[:80],
                         "control": control.strip()[:200], "expires_day": self.day + days}
        self.note(f"{RELEASES[platform][0]}: exception for {len(pinned)} devices, owner {rel.exception['owner']}, {days} days.")

    def advance(self, quiet=False):
        self.day += 1
        for platform, rel in self.releases.items():
            for ring in rel.opened:
                if ring in rel.stopped or (rel.blocker and ring == self.current_ring(platform)):
                    continue
                waiting = [d for d in self._ring(platform, ring, reachable=True) if not d.installed and not d.pinned]
                for d in waiting[: math.ceil(len(waiting) * DAILY_UPTAKE)]:
                    d.installed = True
        if not quiet:
            self.note("Advanced one day.")

    def compliance(self, platform) -> dict:
        rel = self.releases[platform]
        ex = rel.exception if rel.exception and rel.exception["expires_day"] >= self.day else None
        counted = [d for d in self.devices if d.platform == platform and not (ex and d.pinned and not d.installed)]
        done = sum(d.installed for d in counted)
        return {"eligible": len(counted), "installed": done, "pct": round(100 * done / len(counted), 1)}

    def forecast(self, platform) -> float:
        """Compliance on the deadline if each ring is promoted as soon as its gate passes, and nothing else changes."""
        sim = copy.copy(self)
        sim.index = {(platform, i): [copy.copy(d) for d in self.index[platform, i]] for i in range(len(RINGS))}
        sim.devices = [d for ring in sim.index.values() for d in ring]
        sim.releases = {platform: copy.deepcopy(self.releases[platform])}
        sim.log = []
        deadline = self.policy["releases"][platform]["deadline_day"]
        while sim.day < deadline:
            sim.advance(quiet=True)
            gate = sim.gate(platform)
            if gate and all(c["ok"] for c in gate):
                sim.promote(platform)
        return sim.compliance(platform)["pct"]

    def release_view(self, platform) -> dict:
        rel = self.releases[platform]
        name, version, severity, rollback = RELEASES[platform]
        cfg = self.policy["releases"][platform]
        now, forecast = self.compliance(platform), self.forecast(platform)
        current = self.current_ring(platform)
        if current in rel.stopped:
            status = "Rolled back"
        elif rel.blocker:
            status = "Blocked"
        elif forecast < cfg["target_pct"]:
            status = "Will miss target"
        else:
            status = "On track"
        rings = []
        for i, ring in enumerate(RINGS):
            devices = self._ring(platform, i)
            state = "stopped" if i in rel.stopped else "open" if i in rel.opened else "waiting"
            rings.append({"name": ring, "state": state, "devices": len(devices),
                          "installed": sum(d.installed for d in devices), "faults": sum(d.fault for d in devices),
                          "offline": sum(not d.reachable for d in devices),
                          "held": sum(d.pinned and not d.installed for d in devices)})
        return {"platform": platform, "name": name, "version": version, "severity": severity,
                "rollback": rollback, "target": cfg["target_pct"], "deadline_day": cfg["deadline_day"],
                "now": now, "forecast": forecast, "status": status, "current_ring": RINGS[current],
                "rings": rings, "gate": self.gate(platform), "blocker": rel.blocker, "exception": rel.exception,
                "held": sum(r["held"] for r in rings)}

    def board(self) -> dict:
        releases = [self.release_view(p) for p in PLATFORMS]
        return {"day": self.day, "devices": len(self.devices),
                "regions": [r for r, _ in REGIONS], "releases": releases, "log": self.log}
