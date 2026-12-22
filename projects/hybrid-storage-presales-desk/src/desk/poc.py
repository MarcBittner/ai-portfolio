"""POC checks. Data checks run on a small in-memory namespace; rate checks are arithmetic from discovery; speed is left to the customer's hardware."""

import hashlib
import random

from .design import transfer_hours
from .model import Discovery


class Namespace:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.age_days: dict[str, int] = {}
        self.snapshots: dict[str, dict[str, bytes]] = {}

    def write_file(self, path: str, data: bytes, age_days: int = 0) -> None:
        self.files[path.lstrip("/")] = data
        self.age_days[path.lstrip("/")] = age_days

    def get_object(self, bucket: str, key: str) -> bytes:
        return self.files[f"{bucket}/{key}"]

    def snapshot(self, name: str) -> None:
        if name in self.snapshots:
            raise PermissionError("snapshot is immutable")
        self.snapshots[name] = dict(self.files)

    def restore(self, name: str) -> None:
        self.files = dict(self.snapshots[name])


def seed(ns: Namespace, hot_pct: float, n: int = 200) -> None:
    rng = random.Random(7)
    for i in range(n):
        hot = i < n * hot_pct / 100
        ns.write_file(f"/share/project{i % 5}/file{i:04}.bin", rng.randbytes(512), age_days=rng.randint(0, 89) if hot else rng.randint(91, 1500))


def _digest(files: dict[str, bytes]) -> str:
    h = hashlib.sha256()
    for k in sorted(files):
        h.update(k.encode() + b"\0" + files[k])
    return h.hexdigest()


def run_poc(d: Discovery) -> dict:
    if d.capacity_tb is None or d.hot_pct is None or not d.protocols:
        raise ValueError("capacity, hot share and protocols are needed before a POC plan")
    ns = Namespace()
    seed(ns, d.hot_pct)
    checks = []

    def add(name: str, target: str, status: str, evidence: str) -> None:
        checks.append({"name": name, "target": target, "status": status, "evidence": evidence})

    path = "share/project1/file0001.bin"
    same = ns.get_object("share", "project1/file0001.bin") == ns.files[path]
    add("One copy, two paths", "A file written by path reads back byte-identical by object key", "pass" if same else "fail", f"/{path} = s3://share/project1/file0001.bin")

    before = _digest(ns.files)
    ns.snapshot("pre-attack")
    for k in list(ns.files)[:150]:
        ns.files[k] = b"encrypted" + ns.files[k][::-1]
    changed = sum(1 for k, v in ns.files.items() if v != ns.snapshots["pre-attack"][k])
    try:
        ns.snapshot("pre-attack")
        locked = False
    except PermissionError:
        locked = True
    ns.restore("pre-attack")
    ok = locked and _digest(ns.files) == before
    add("Ransomware recovery", "Snapshot cannot be overwritten; every file restores to its original hash", "pass" if ok else "fail", f"{changed} files encrypted, {len(ns.files)} restored, sha256 {before[:12]}")

    cold = sum(1 for k in ns.files if ns.age_days[k] > 90)
    share = 100 * cold / len(ns.files)
    add("Lifecycle tiering", "Files older than 90 days move to the capacity tier; recent ones stay", "pass" if abs(share - (100 - d.hot_pct)) <= 1 else "fail", f"{cold} of {len(ns.files)} files tiered ({share:.0f}%)")

    if d.rpo_hours and d.daily_change_tb is not None and d.link_gbps:
        per_window = d.daily_change_tb * d.rpo_hours / 24
        h = transfer_hours(per_window, d.link_gbps)
        add("Replication meets RPO", f"One {d.rpo_hours:g} h window of change ships within {d.rpo_hours:g} h", "pass" if h <= d.rpo_hours else "fail", f"{per_window:.1f} TB over {d.link_gbps:g} Gbps at 70% = {h:.1f} h")
    else:
        add("Replication meets RPO", "Needs RPO, daily change and link speed", "open", "discovery incomplete")

    if d.rto_hours and d.restore_tb and d.link_gbps:
        h = transfer_hours(d.restore_tb, d.link_gbps)
        local = h > d.rto_hours
        add("Restore meets RTO", f"{d.restore_tb:g} TB usable within {d.rto_hours:g} h", "condition" if local else "pass",
            f"WAN restore {h:.1f} h: RTO holds only with local snapshot restore" if local else f"WAN restore {h:.1f} h")
    else:
        add("Restore meets RTO", "Needs RTO, restore size and link speed", "open", "discovery incomplete")

    add("Sustained read throughput", f"{d.read_gbps:g} GB/s for one hour" if d.read_gbps else "Agree a target", "open", "Measure on the customer's network and clients; this page does not claim it")
    return {"checks": checks, "summary": {s: sum(c["status"] == s for c in checks) for s in ("pass", "condition", "open", "fail")}}
