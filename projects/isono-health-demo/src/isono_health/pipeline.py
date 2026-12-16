from __future__ import annotations

import hashlib
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

CHUNK_BYTES = 128
MAX_ATTEMPTS = 3
BACKOFF_S = (1, 2, 4)
STAGES = ("received", "verified", "deidentified", "converted", "indexed")
STAGE_MS = {"received": 40, "verified": 120, "deidentified": 310, "converted": 940, "indexed": 60}
CLOCK_BASE = datetime(2026, 3, 2, 8, 0, tzinfo=timezone.utc)

TIER_RATE = {"hot": 0.020, "nearline": 0.010, "coldline": 0.004}
TIER_LOAD_MS = {"hot": 220, "nearline": 1100, "coldline": 3200}
CACHE_HIT_MS = 35
CACHE_SLOTS = 10
TIER_AGE_DAYS = {"nearline": 30, "coldline": 90}

SLO_TARGET = 0.99
SLO_WINDOW = {"total": 1240, "bad": 11}

CLINICS = {
    "northgate": {"name": "Northgate Clinic", "device": "ATUSA-SIM-01", "online": True},
    "riverside": {"name": "Riverside Imaging", "device": "ATUSA-SIM-02", "online": True},
    "lakeview": {"name": "Lakeview Mobile Unit", "device": "ATUSA-SIM-03", "online": False},
}

USERS = {
    "dr.lindqvist": {"role": "radiologist", "clinic": None},
    "dr.rao": {"role": "clinician", "clinic": "northgate"},
    "kim.frontdesk": {"role": "front_desk", "clinic": None},
    "patel.ops": {"role": "ops_admin", "clinic": None},
}
POLICY = {
    "view_image": {"clinician", "radiologist"},
    "view_audit": {"ops_admin", "radiologist"},
    "manage_uploads": {"ops_admin", "radiologist"},
    "promote_model": {"ops_admin", "radiologist"},
    "list_scans": {"clinician", "radiologist", "front_desk", "ops_admin"},
}

EVAL_THRESHOLDS = {"sensitivity": 0.90, "specificity": 0.80}
EVAL_TABLE = {
    "v0.1": {"sensitivity": 0.91, "specificity": 0.83},
    "v0.2": {"sensitivity": 0.87, "specificity": 0.85},
    "v0.3": {"sensitivity": 0.93, "specificity": 0.86},
}


class PipelineError(Exception):
    def __init__(self, status: int, message: str, **extra):
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def chunk_bytes(scan_id: str, i: int) -> bytes:
    return hashlib.sha256(f"{scan_id}:{i}".encode()).digest() * (CHUNK_BYTES // 32)


def scan_checksum(scan_id: str, n: int) -> str:
    h = hashlib.sha256()
    for i in range(n):
        h.update(chunk_bytes(scan_id, i))
    return h.hexdigest()


def tier_for_age(age_days: int) -> str:
    if age_days > TIER_AGE_DAYS["coldline"]:
        return "coldline"
    if age_days > TIER_AGE_DAYS["nearline"]:
        return "nearline"
    return "hot"


def authorize(user: str, action: str, scan: dict | None = None) -> tuple[bool, str]:
    u = USERS.get(user)
    if u is None:
        return False, "unknown user"
    if u["role"] not in POLICY.get(action, set()):
        return False, f"role {u['role']} may not {action}"
    if action == "view_image" and u["role"] == "clinician" and scan and scan["clinic"] != u["clinic"]:
        return False, "clinician may only open scans from their own clinic"
    return True, "allowed"


class Sim:
    def __init__(self) -> None:
        self.tick = 0
        self.clinics = {k: dict(v) for k, v in CLINICS.items()}
        self.scans: OrderedDict[str, dict] = OrderedDict()
        self.chunks: dict[str, dict[int, bytes]] = {}
        self.dlq: list[str] = []
        self.audit: list[dict] = []
        self.events: list[dict] = []
        self.cache: list[str] = []
        self.slo = dict(SLO_WINDOW)
        self.duplicates_ignored = 0
        self.models = self._seed_models()
        self._seed()

    def now(self) -> str:
        return (CLOCK_BASE + timedelta(seconds=self.tick)).strftime("%Y-%m-%d %H:%M:%S")

    def advance(self, seconds: int = 1) -> None:
        self.tick += seconds

    def event(self, scan_id: str, kind: str, detail: str) -> None:
        self.advance(1)
        self.events.append({"seq": len(self.events) + 1, "t": self.now(), "scan": scan_id, "kind": kind, "detail": detail})

    def log_audit(self, user: str, action: str, target: str, decision: str, reason: str) -> dict:
        self.advance(5)
        row = {
            "seq": len(self.audit) + 1, "t": self.now(), "user": user,
            "role": USERS.get(user, {}).get("role", "unknown"), "action": action,
            "target": target, "decision": decision, "reason": reason,
        }
        self.audit.append(row)
        return row

    def _new_scan(self, scan_id: str, clinic: str, n_chunks: int, age_days: int, status: str) -> dict:
        num = int(scan_id.split("-")[1])
        scan = {
            "id": scan_id, "clinic": clinic, "patient_id": f"P-{1000 + num}",
            "chunks_total": n_chunks, "size_mb": n_chunks * 14, "status": status,
            "checksum": scan_checksum(scan_id, n_chunks),
            "stages": dict.fromkeys(STAGES), "age_days": age_days,
            "attempts": 0, "last_error": None, "seed": num * 7919, "deid": None,
        }
        self.scans[scan_id] = scan
        return scan

    def _finish(self, scan: dict) -> None:
        num = int(scan["id"].split("-")[1])
        scan["stages"] = dict(STAGE_MS)
        scan["status"] = "indexed"
        scan["deid"] = {
            "before": {"name": f"Synthetic Patient {1000 + num}", "dob": "1971-04-09", "patient_id": scan["patient_id"]},
            "after": {"pseudonym": "PSN-" + sha(scan["id"].encode())[:8], "age_band": "50-59"},
        }

    def _seed(self) -> None:
        clinics = ["northgate", "riverside", "northgate"]
        for i in range(1, 26):
            s = self._new_scan(f"SCN-{i:04d}", clinics[i % 3], 6 + i % 4, (26 - i) * 5, "indexed")
            self._finish(s)
        for i in (26, 27, 28):
            self._new_scan(f"SCN-{i:04d}", "lakeview", 6 + i % 3, 0, "queued")
        s = self._new_scan("SCN-0029", "riverside", 8, 0, "interrupted")
        self.chunks[s["id"]] = {i: chunk_bytes(s["id"], i) for i in range(3)}
        s = self._new_scan("SCN-0030", "northgate", 7, 0, "dead_letter")
        s["last_error"] = "chunk 3 checksum mismatch after 3 attempts"
        s["attempts"] = MAX_ATTEMPTS
        self.dlq.append(s["id"])
        self.cache = [f"SCN-{i:04d}" for i in range(16, 26)]
        for sid, kind, detail in (
            ("SCN-0029", "offline", "device went offline after chunk 2"),
            ("SCN-0030", "dead_letter", "chunk 3 checksum mismatch after 3 attempts"),
        ):
            self.event(sid, kind, detail)

    def _seed_models(self) -> dict:
        def run(v: str) -> dict:
            sc = EVAL_TABLE[v]
            return {"scores": sc, "passed": all(sc[k] >= EVAL_THRESHOLDS[k] for k in EVAL_THRESHOLDS)}
        return {
            "name": "atusa-triage (investigational, not for clinical use)",
            "eval_set": "synthetic-eval-set-A, 200 invented cases",
            "thresholds": EVAL_THRESHOLDS,
            "current": "v0.1",
            "versions": {
                "v0.1": {"stage": "promoted", "eval": run("v0.1")},
                "v0.2": {"stage": "candidate", "eval": run("v0.2")},
                "v0.3": {"stage": "candidate", "eval": None},
            },
            "_run": run,
        }

    def get(self, scan_id: str) -> dict:
        scan = self.scans.get(scan_id)
        if scan is None:
            raise PipelineError(404, f"unknown scan {scan_id}")
        return scan

    def scan_count(self) -> int:
        return len(self.scans)

    def next_missing(self, scan_id: str) -> int:
        have = self.chunks.get(scan_id, {})
        n = self.scans[scan_id]["chunks_total"]
        return next((i for i in range(n) if i not in have), n)

    def begin(self, scan_id: str, clinic: str, chunks_total: int, checksum: str) -> tuple[dict, bool]:
        if clinic not in self.clinics:
            raise PipelineError(404, f"unknown clinic {clinic}")
        if not 1 <= chunks_total <= 64:
            raise PipelineError(422, "chunks_total must be 1..64")
        existing = self.scans.get(scan_id)
        if existing:
            if existing["checksum"] != checksum:
                raise PipelineError(409, "scan id exists with a different checksum", scan_id=scan_id)
            self.duplicates_ignored += 1
            self.event(scan_id, "duplicate_begin", "same scan id and checksum: existing scan returned")
            return existing, False
        num = len(self.scans) + 1
        s = self._new_scan(scan_id, clinic, chunks_total, 0, "uploading")
        s["checksum"] = checksum
        s["patient_id"] = f"P-{1000 + num}"
        self.chunks[scan_id] = {}
        self.event(scan_id, "begin", f"{chunks_total} chunks declared")
        return s, True

    def put_chunk(self, scan_id: str, idx: int, data: bytes, digest: str) -> dict:
        scan = self.get(scan_id)
        if not 0 <= idx < scan["chunks_total"]:
            raise PipelineError(422, "chunk index out of range")
        if scan["status"] == "indexed" or idx in self.chunks.get(scan_id, {}):
            return {"duplicate": True, "received": sorted(self.chunks.get(scan_id, {}))}
        if sha(data) != digest:
            scan["attempts"] += 1
            scan["last_error"] = f"chunk {idx} checksum mismatch"
            self.event(scan_id, "chunk_rejected", f"chunk {idx}: sha256 does not match the declared digest")
            raise PipelineError(422, "chunk checksum mismatch", index=idx)
        self.chunks.setdefault(scan_id, {})[idx] = data
        scan["status"] = "uploading"
        return {"duplicate": False, "received": sorted(self.chunks[scan_id])}

    def complete(self, scan_id: str, checksum: str) -> dict:
        scan = self.get(scan_id)
        if checksum != scan["checksum"]:
            raise PipelineError(409, "checksum differs from the one declared at begin")
        if scan["status"] == "indexed":
            self.duplicates_ignored += 1
            self.event(scan_id, "duplicate_ignored", "already indexed: no second scan created")
            return {"duplicate": True, "scan": scan}
        have = self.chunks.get(scan_id, {})
        missing = [i for i in range(scan["chunks_total"]) if i not in have]
        if missing:
            raise PipelineError(409, "chunks missing", missing=missing)
        joined = hashlib.sha256()
        for i in range(scan["chunks_total"]):
            joined.update(have[i])
        if joined.hexdigest() != scan["checksum"]:
            self._dead_letter(scan, "assembled volume checksum mismatch")
            raise PipelineError(422, "assembled checksum mismatch")
        for st in STAGES:
            self.event(scan_id, st, f"{st} in {STAGE_MS[st]} ms (simulated)")
        self._finish(scan)
        self.slo["total"] += 1
        return {"duplicate": False, "scan": scan}

    def _dead_letter(self, scan: dict, why: str) -> None:
        scan["status"] = "dead_letter"
        scan["last_error"] = why
        if scan["id"] not in self.dlq:
            self.dlq.append(scan["id"])
        self.slo["total"] += 1
        self.slo["bad"] += 1
        self.event(scan["id"], "dead_letter", why)

    def device_upload(self, scan_id: str, fault: str | None = None) -> dict:
        scan = self.get(scan_id)
        clinic = self.clinics[scan["clinic"]]
        if not clinic["online"]:
            raise PipelineError(409, "device offline: scan stays queued on the device")
        if scan["status"] == "dead_letter":
            raise PipelineError(409, "scan is in the dead-letter queue: requeue it first")
        n = scan["chunks_total"]
        first = self.next_missing(scan_id)
        log: list[str] = []
        resumed_from = first if first else None
        if resumed_from:
            self.event(scan_id, "resume", f"resuming at chunk {first} of {n}")
            log.append(f"resumed from chunk {first}")
        corrupt_at = n // 2
        for i in range(first, n):
            if fault == "offline_mid_upload" and i == n // 2:
                clinic["online"] = False
                scan["status"] = "interrupted"
                self.event(scan_id, "offline", f"device went offline after chunk {i - 1}")
                log.append(f"device offline after chunk {i - 1}; {i} of {n} chunks stored")
                return {"scan": scan, "log": log, "resumed_from": resumed_from, "indexed": False}
            good = chunk_bytes(scan_id, i)
            stored = False
            for attempt in range(1, MAX_ATTEMPTS + 1):
                payload = good
                if i == corrupt_at and (fault == "corrupt_always" or (fault == "corrupt_chunk" and attempt == 1)):
                    payload = bytes([good[0] ^ 0xFF]) + good[1:]
                try:
                    self.put_chunk(scan_id, i, payload, sha(good))
                    stored = True
                    if attempt > 1:
                        log.append(f"chunk {i} accepted on attempt {attempt}")
                    break
                except PipelineError as e:
                    if e.status != 422:
                        raise
                    wait = BACKOFF_S[attempt - 1]
                    self.advance(wait)
                    log.append(f"chunk {i} rejected (attempt {attempt}); retry after {wait} s")
            if not stored:
                self._dead_letter(scan, f"chunk {i} checksum mismatch after {MAX_ATTEMPTS} attempts")
                log.append(f"chunk {i} failed {MAX_ATTEMPTS} times: dead-lettered")
                return {"scan": scan, "log": log, "resumed_from": resumed_from, "indexed": False}
        self.complete(scan_id, scan["checksum"])
        log.append("verified, de-identified, converted, indexed")
        out = {"scan": scan, "log": log, "resumed_from": resumed_from, "indexed": scan["status"] == "indexed"}
        if fault == "duplicate":
            before = self.scan_count()
            for i in range(n):
                self.put_chunk(scan_id, i, chunk_bytes(scan_id, i), sha(chunk_bytes(scan_id, i)))
            again = self.complete(scan_id, scan["checksum"])
            log.append(f"device re-sent all {n} chunks and complete: server said already stored, no new scan" if again["duplicate"] else f"device re-sent all {n} chunks and complete: stored as a new scan")
            out["duplicate_pass"] = {"duplicate": again["duplicate"], "scans_before": before, "scans_after": self.scan_count()}
        return out

    def new_device_scan(self, clinic: str, fault: str | None) -> dict:
        if clinic not in self.clinics:
            raise PipelineError(404, f"unknown clinic {clinic}")
        if not self.clinics[clinic]["online"]:
            raise PipelineError(409, "device offline: bring it online first")
        num = len(self.scans) + 1
        scan_id = f"SCN-{num:04d}"
        n = 8
        self.begin(scan_id, clinic, n, scan_checksum(scan_id, n))
        return self.device_upload(scan_id, fault)

    def set_online(self, clinic: str, online: bool) -> dict:
        if clinic not in self.clinics:
            raise PipelineError(404, f"unknown clinic {clinic}")
        self.clinics[clinic]["online"] = online
        results = []
        if online:
            for s in list(self.scans.values()):
                if s["clinic"] == clinic and s["status"] in ("queued", "interrupted"):
                    r = self.device_upload(s["id"])
                    results.append({"scan": s["id"], "resumed_from": r["resumed_from"], "indexed": r["indexed"], "log": r["log"]})
        return {"clinic": clinic, "online": online, "uploads": results}

    def requeue(self, scan_id: str) -> dict:
        scan = self.get(scan_id)
        if scan["status"] != "dead_letter":
            raise PipelineError(409, "only dead-lettered scans can be requeued")
        if scan_id in self.dlq:
            self.dlq.remove(scan_id)
        scan["status"] = "interrupted"
        scan["last_error"] = None
        self.event(scan_id, "requeue", "removed from the dead-letter queue")
        return self.device_upload(scan_id)

    def view(self, user: str, scan_id: str) -> dict:
        scan = self.get(scan_id)
        ok, why = authorize(user, "view_image", scan)
        if not ok:
            self.log_audit(user, "view_image", scan_id, "deny", why)
            raise PipelineError(403, why)
        if scan["status"] != "indexed":
            raise PipelineError(409, "scan is not indexed yet")
        tier = tier_for_age(scan["age_days"])
        hit = scan_id in self.cache
        if hit:
            self.cache.remove(scan_id)
            load_ms = CACHE_HIT_MS
        else:
            load_ms = TIER_LOAD_MS[tier] + scan["size_mb"] * 2
        self.cache.append(scan_id)
        del self.cache[:-CACHE_SLOTS]
        row = self.log_audit(user, "view_image", scan_id, "allow", "cache hit" if hit else f"restored from {tier}")
        return {
            "scan": scan_id, "cache_hit": hit, "load_ms": load_ms, "tier": tier,
            "cost_per_scan_month": self.cost(scan), "volume": {"seed": scan["seed"], "size": 48},
            "audit_seq": row["seq"],
        }

    @staticmethod
    def cost(scan: dict) -> float:
        return round(scan["size_mb"] / 1024 * TIER_RATE[tier_for_age(scan["age_days"])], 5)

    def slo_view(self) -> dict:
        ratio = self.slo["bad"] / self.slo["total"]
        burn = ratio / (1 - SLO_TARGET)
        return {
            "target": SLO_TARGET, "window": "30 days, invented counts", "total": self.slo["total"],
            "bad": self.slo["bad"], "burn_rate": round(burn, 2),
            "budget_remaining_pct": round(max(0.0, 1 - burn) * 100, 1), "paging": burn >= 1,
        }

    def evaluate(self, version: str) -> dict:
        m = self.models
        if version not in m["versions"]:
            raise PipelineError(404, f"unknown version {version}")
        m["versions"][version]["eval"] = m["_run"](version)
        return m["versions"][version]

    def promote(self, user: str, version: str) -> dict:
        m = self.models
        if version not in m["versions"]:
            raise PipelineError(404, f"unknown version {version}")
        ok, why = authorize(user, "promote_model")
        if not ok:
            self.log_audit(user, "promote_model", version, "deny", why)
            raise PipelineError(403, why)
        ev = m["versions"][version]["eval"]
        if ev is None:
            reason = f"{version} has no evaluation run"
        elif not ev["passed"]:
            low = [k for k in EVAL_THRESHOLDS if ev["scores"][k] < EVAL_THRESHOLDS[k]]
            reason = f"{version} failed evaluation: {', '.join(low)} below threshold"
        else:
            reason = ""
        if reason:
            self.log_audit(user, "promote_model", version, "deny", reason)
            raise PipelineError(409, "promotion refused", reason=reason)
        m["versions"][m["current"]]["stage"] = "retired"
        m["versions"][version]["stage"] = "promoted"
        m["current"] = version
        self.log_audit(user, "promote_model", version, "allow", "evaluation passed")
        return {"promoted": version}

    def role_matrix(self) -> list[dict]:
        probes = [
            ("view_image", "SCN-0003", self.scans["SCN-0003"]),
            ("view_image", "SCN-0001", self.scans["SCN-0001"]),
            ("view_audit", "audit log", None),
            ("manage_uploads", "dead-letter queue", None),
            ("promote_model", "model registry", None),
        ]
        rows = []
        for user, u in USERS.items():
            for action, target, scan in probes:
                ok, why = authorize(user, action, scan)
                rows.append({
                    "user": user, "role": u["role"], "action": action,
                    "target": target + (f" ({scan['clinic']})" if scan else ""),
                    "allowed": ok, "reason": why,
                })
        return rows
