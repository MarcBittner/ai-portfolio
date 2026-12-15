from __future__ import annotations

import math

WARM_MS = 70
CLAIM_MS = 30
ATTACH_MS = 40

CLASSES: dict[str, dict[str, int]] = {
    "python-slim": {"pull": 1600, "runtime": 500, "mount": 300},
    "python-gpu": {"pull": 2500, "runtime": 800, "mount": 300},
}
GPU_TARGET = 4
SLIM_TARGET = 20

HOST_SPECS = [
    ("h1", "zone-a", False),
    ("h2", "zone-a", False),
    ("h3", "zone-b", True),
    ("h4", "zone-b", True),
]
TENANTS = ["tenant-a", "tenant-b", "tenant-c"]
EGRESS: dict[str, list[str]] = {
    "tenant-a": ["pypi.org", "files.pythonhosted.org", "s3.us-east-1.amazonaws.com"],
    "tenant-b": ["pypi.org", "files.pythonhosted.org"],
    "tenant-c": ["pypi.org", "files.pythonhosted.org", "warehouse.tenant-c.example"],
}
SUBNET = {"tenant-a": "10.20.1.0/24", "tenant-b": "10.20.2.0/24", "tenant-c": "10.20.3.0/24"}
METADATA_IP = "169.254.169.254"

SLOTS_PER_HOST = 64
BOOT_LANES = 16
LIMIT_BURST = 50
LIMIT_REFILL_PER_S = 10
REAPER_IDLE_S = 600
SLO_TARGET_MS = 150
SLO_OBJECTIVE = 0.95

HOST_USD_HR = {False: 0.68, True: 3.06}
SPOT_FACTOR = 0.35
RIGHTSIZE_COST = 0.70
RIGHTSIZE_BOOT = 1.15

OPERATOR = "sso:ops-oncall@fleet.example"
AUDIT_CAP = 5000


class Cluster:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.now = 0
        self.seq = 0
        self.audit: list[dict] = []
        self.sessions: dict[str, dict] = {}
        self.next_sid = 1
        self.hosts = {h: {"zone": z, "gpu": g, "healthy": True} for h, z, g in HOST_SPECS}
        self.warm = {h: {c: 0 for c in CLASSES} for h in self.hosts}
        self.pending: list[tuple[int, str, str]] = []
        self.lanes = {h: [0] * BOOT_LANES for h in self.hosts}
        self.buckets = {t: {"tokens": float(LIMIT_BURST), "at": 0} for t in TENANTS}
        self.starts: list[dict] = []
        self.rejects = {t: {"rate_limited": 0, "no_capacity": 0} for t in TENANTS}
        self.isolation = True
        self.spot = False
        self.rightsize = False
        self.pool_target = SLIM_TARGET
        self.user_actions = 0
        self.last_narration = ""
        self._refill(instant=True)
        self._seed()
        self.user_actions = 0

    def _seed(self) -> None:
        spike: list[dict] = []
        for i in range(60):
            self.advance(5)
            self.start(TENANTS[i % 3], "python-gpu" if i % 10 == 9 else "python-slim")
            if i == 40:
                spike = [self.start("tenant-c") for _ in range(55)]
        warm = sum(1 for r in spike if r["ok"] and r["session"]["from"] == "warm")
        cold = sum(1 for r in spike if r["ok"] and r["session"]["from"] == "cold")
        refused = sum(1 for r in spike if not r["ok"])
        self.last_narration = (
            f"Pre-run example wp-004: 60 sessions over five virtual minutes, then a burst of 55 "
            f"from tenant-c at 3:25. {warm} started warm at {WARM_MS} ms, {cold} cold-booted "
            f"and the limiter refused {refused}."
        )

    def _boot_ms(self, cls: str) -> int:
        c = CLASSES[cls]
        ms = c["pull"] + c["runtime"] + c["mount"]
        return round(ms * RIGHTSIZE_BOOT) if self.rightsize else ms

    def _emit(self, actor: str, action: str, tenant: str | None, host: str | None,
              session: str | None, decision: str, reason: str) -> None:
        self.seq += 1
        self.audit.append({
            "seq": self.seq, "t_ms": self.now, "actor": actor, "action": action,
            "tenant": tenant, "host": host, "session": session,
            "decision": decision, "reason": reason,
        })
        if len(self.audit) > AUDIT_CAP:
            del self.audit[: len(self.audit) - AUDIT_CAP]

    def _eligible(self, cls: str) -> list[str]:
        return [
            h for h, v in self.hosts.items()
            if v["healthy"] and (v["gpu"] or cls != "python-gpu")
        ]

    def _running(self, h: str) -> int:
        return sum(1 for s in self.sessions.values() if s["host"] == h)

    def _used(self, h: str) -> int:
        warm = sum(self.warm[h].values())
        pend = sum(1 for _, ph, _c in self.pending if ph == h)
        return self._running(h) + warm + pend

    def _free(self, h: str) -> int:
        return SLOTS_PER_HOST - self._used(h)

    def _pool_load(self, h: str, cls: str) -> int:
        return self.warm[h][cls] + sum(1 for _, ph, c in self.pending if ph == h and c == cls)

    def _target(self, cls: str) -> int:
        return self.pool_target if cls == "python-slim" else GPU_TARGET

    def _refill(self, instant: bool = False) -> None:
        for cls in CLASSES:
            elig = self._eligible(cls)
            if not elig:
                continue
            have = sum(self.warm[h][cls] for h in elig)
            have += sum(1 for _, h, c in self.pending if c == cls and h in elig)
            while have > self._target(cls):
                h = max((x for x in elig if self.warm[x][cls] > 0), key=lambda x, k=cls: (
                    self.warm[x][k], x), default=None)
                if h is None:
                    break
                self.warm[h][cls] -= 1
                have -= 1
            for _ in range(max(0, self._target(cls) - have)):
                cand = [h for h in elig if self._free(h) > 0]
                if not cand:
                    break
                h = min(cand, key=lambda x, k=cls: (self._pool_load(x, k), x))
                if instant:
                    self.warm[h][cls] += 1
                else:
                    self.pending.append((self.now + self._boot_ms(cls), h, cls))

    def _bucket_take(self, tenant: str) -> bool:
        b = self.buckets[tenant]
        elapsed = max(0, self.now - b["at"])
        b["tokens"] = min(float(LIMIT_BURST), b["tokens"] + elapsed / 1000 * LIMIT_REFILL_PER_S)
        b["at"] = self.now
        if b["tokens"] >= 1:
            b["tokens"] -= 1
            return True
        return False

    def _place(self, tenant: str, cls: str) -> dict | None:
        warm_hosts = [h for h in self._eligible(cls) if self.warm[h][cls] > 0]
        if warm_hosts:
            h = max(warm_hosts, key=lambda x: (self.warm[x][cls], -ord(x[-1])))
            self.warm[h][cls] -= 1
            return {"host": h, "from": "warm", "ms": WARM_MS, "parts": [
                {"name": "claim", "ms": CLAIM_MS}, {"name": "network attach", "ms": ATTACH_MS},
            ]}
        cand = [h for h in self._eligible(cls) if self._free(h) > 0]
        if not cand:
            return None

        def lane_ready(x: str) -> int:
            return max(self.now, min(self.lanes[x]))

        h = min(cand, key=lambda x: (lane_ready(x), -self._free(x), x))
        idx = self.lanes[h].index(min(self.lanes[h]))
        begin = max(self.now, self.lanes[h][idx])
        c = CLASSES[cls]
        scale = RIGHTSIZE_BOOT if self.rightsize else 1
        parts = [
            {"name": "queue wait", "ms": begin - self.now},
            {"name": "image pull", "ms": round(c["pull"] * scale)},
            {"name": "runtime", "ms": round(c["runtime"] * scale)},
            {"name": "mount", "ms": round(c["mount"] * scale)},
        ]
        total = sum(p["ms"] for p in parts)
        self.lanes[h][idx] = self.now + total
        return {"host": h, "from": "cold", "ms": total, "parts": parts}

    def _admit(self, tenant: str, cls: str, placed: dict, actor: str, kind: str) -> dict:
        sid = f"s-{self.next_sid:04d}"
        self.next_sid += 1
        work_s = 30 + (self.next_sid * 37) % 240
        sess = {
            "id": sid, "tenant": tenant, "cls": cls, "host": placed["host"],
            "from": placed["from"], "start_ms": placed["ms"], "parts": placed["parts"],
            "started_at": self.now, "ready_at": self.now + placed["ms"],
            "last_active": self.now + placed["ms"] + work_s * 1000,
        }
        self.sessions[sid] = sess
        self.starts.append({
            "t": self.now, "tenant": tenant, "cls": cls, "host": placed["host"],
            "kind": kind, "from": placed["from"], "ms": placed["ms"], "ok": True,
        })
        return sess

    def start(self, tenant: str, cls: str = "python-slim", actor: str = "user:analyst") -> dict:
        if tenant not in TENANTS:
            raise ValueError(f"unknown tenant {tenant}")
        if cls not in CLASSES:
            raise ValueError(f"unknown runtime class {cls}")
        if not self._bucket_take(tenant):
            self.rejects[tenant]["rate_limited"] += 1
            self._emit(actor, "session.start", tenant, None, None, "deny", "rate_limited")
            return {"ok": False, "reason": "rate_limited", "tenant": tenant}
        placed = self._place(tenant, cls)
        if placed is None:
            self.rejects[tenant]["no_capacity"] += 1
            self.starts.append({
                "t": self.now, "tenant": tenant, "cls": cls, "host": None,
                "kind": "start", "from": None, "ms": None, "ok": False,
            })
            self._emit(actor, "session.start", tenant, None, None, "deny", "no_capacity")
            return {"ok": False, "reason": "no_capacity", "tenant": tenant}
        sess = self._admit(tenant, cls, placed, actor, "start")
        why = "warm pool hit" if sess["from"] == "warm" else "cold boot"
        self._emit(actor, "session.start", tenant, sess["host"], sess["id"], "allow", why)
        self._refill()
        return {"ok": True, "session": sess, "tenant": tenant}

    def advance(self, seconds: int) -> dict:
        end = self.now + int(seconds) * 1000
        reaped = 0
        while True:
            due = [
                (s["last_active"] + REAPER_IDLE_S * 1000, sid)
                for sid, s in self.sessions.items()
                if s["last_active"] + REAPER_IDLE_S * 1000 <= end
            ]
            ready = [p for p in self.pending if p[0] <= end]
            if not due and not ready:
                break
            t_due = min(due)[0] if due else math.inf
            t_ready = min(p[0] for p in ready) if ready else math.inf
            if t_ready <= t_due:
                p = min(ready)
                self.pending.remove(p)
                self.now = max(self.now, p[0])
                self.warm[p[1]][p[2]] += 1
            else:
                t, sid = min(due)
                self.now = max(self.now, t)
                s = self.sessions.pop(sid)
                reaped += 1
                self._emit("reaper", "session.reap", s["tenant"], s["host"], sid,
                           "allow", f"idle {REAPER_IDLE_S // 60} min")
                self._refill()
        self.now = end
        self._refill()
        return {"reaped": reaped}

    def fail_host(self, h: str) -> dict:
        if h not in self.hosts:
            raise ValueError(f"unknown host {h}")
        if not self.hosts[h]["healthy"]:
            return {"moved": 0, "lost": 0, "already_down": True}
        self.hosts[h]["healthy"] = False
        self._emit(OPERATOR, "host.fail", None, h, None, "allow", "simulated node loss")
        self.warm[h] = {c: 0 for c in CLASSES}
        self.pending = [p for p in self.pending if p[1] != h]
        moved = lost = 0
        for sid in [s for s, v in self.sessions.items() if v["host"] == h]:
            old = self.sessions.pop(sid)
            placed = self._place(old["tenant"], old["cls"])
            if placed is None:
                lost += 1
                self.starts.append({
                    "t": self.now, "tenant": old["tenant"], "cls": old["cls"], "host": None,
                    "kind": "reschedule", "from": None, "ms": None, "ok": False,
                })
                self._emit("scheduler", "session.reschedule", old["tenant"], h, sid,
                           "deny", "no_capacity")
                continue
            sess = self._admit(old["tenant"], old["cls"], placed, "scheduler", "reschedule")
            sess["last_active"] = max(old["last_active"], sess["ready_at"])
            moved += 1
            self._emit("scheduler", "session.reschedule", old["tenant"], placed["host"],
                       sess["id"], "allow", f"from {h} ({placed['from']})")
        self._refill()
        return {"moved": moved, "lost": lost, "already_down": False}

    def recover_host(self, h: str) -> None:
        if h not in self.hosts:
            raise ValueError(f"unknown host {h}")
        self.hosts[h]["healthy"] = True
        self._emit(OPERATOR, "host.recover", None, h, None, "allow", "node rejoined")
        self._refill()

    def set_isolation(self, enabled: bool) -> None:
        self.isolation = enabled
        self._emit(OPERATOR, "policy.isolation", None, None, None, "allow",
                   "default-deny egress enabled" if enabled else "default-deny egress DISABLED")

    def configure(self, pool_target: int | None, spot: bool | None, rightsize: bool | None) -> None:
        if pool_target is not None:
            self.pool_target = max(0, min(80, pool_target))
        if spot is not None:
            self.spot = spot
        if rightsize is not None:
            self.rightsize = rightsize
        self._emit(OPERATOR, "config.change", None, None, None, "allow",
                   f"pool_target={self.pool_target} spot={self.spot} rightsize={self.rightsize}")
        self._refill()

    def egress_decision(self, tenant: str, dest: str) -> dict:
        if tenant not in TENANTS:
            raise ValueError(f"unknown tenant {tenant}")
        dest = dest.strip()
        if dest == METADATA_IP:
            return {"allowed": False, "rule": "node metadata address is always blocked"}
        if dest in TENANTS:
            if dest == tenant:
                return {"allowed": True, "rule": "same tenant"}
            if self.isolation:
                return {"allowed": False, "rule": "default-deny: cross-tenant traffic"}
            return {"allowed": True, "rule": "LEAK: isolation control is off"}
        if not self.isolation:
            return {"allowed": True, "rule": "isolation control is off: egress open"}
        if dest in EGRESS[tenant]:
            return {"allowed": True, "rule": f"allowlist match for {tenant}"}
        return {"allowed": False, "rule": "default-deny: not on the tenant allowlist"}

    def probe(self, tenant: str, dest: str, actor: str = "user:analyst") -> dict:
        d = self.egress_decision(tenant, dest)
        self._emit(actor, "egress.probe", tenant, None, None,
                   "allow" if d["allowed"] else "deny", f"{dest}: {d['rule']}")
        return d

    def matrix(self) -> list[dict]:
        cells = []
        for s in TENANTS:
            for d in TENANTS:
                r = self.egress_decision(s, d)
                state = "same" if s == d else ("leak" if r["allowed"] else "denied")
                cells.append({"src": s, "dst": d, "allowed": r["allowed"],
                              "state": state, "rule": r["rule"]})
        return cells

    def counts(self) -> dict:
        return {
            "running": len(self.sessions),
            "warm": sum(sum(w.values()) for w in self.warm.values()),
            "warming": len(self.pending),
        }
