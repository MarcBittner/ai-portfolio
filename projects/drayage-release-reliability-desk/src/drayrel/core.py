import copy
import json
import threading
from datetime import UTC, datetime
from pathlib import Path

import yaml

HERE = Path(__file__).parent
PLATFORM = json.loads((HERE / "platform.json").read_text())

PAGE_1H, PAGE_6H, TICKET_6H = 14.4, 6.0, 1.0
RTO_TARGET_MIN, RPO_TARGET_MIN = 30, 5
SECRET_WORDS = ("PASSWORD", "SECRET", "TOKEN", "KEY", "CREDENTIAL")


class Refused(Exception):
    pass


def burn_rate(total, bad, slo):
    return (bad / total) / (1 - slo)


def budget_left(total, bad, slo):
    return 1 - bad / (total * (1 - slo))


def alert_level(one_hour, six_hour):
    if one_hour > PAGE_1H or six_hour > PAGE_6H:
        return "page"
    return "ticket" if six_hour > TICKET_6H else "ok"


def rendered(release_id):
    docs = yaml.safe_load_all((HERE / "rendered" / f"{release_id}.yaml").read_text())
    return {d["kind"]: d for d in docs if d}


def scan_gate(release):
    bad = [f for f in release["findings"] if f["severity"] in ("critical", "high") and f.get("fixed_in")]
    if bad:
        return False, "; ".join(f"{f['id']} ({f['severity']}) in {f['package']}, fixed in {f['fixed_in']}" for f in bad)
    return True, f"{len(release['findings'])} findings, none critical or high with a fix available"


def policy_gate(manifests):
    spec = manifests["Deployment"]["spec"]
    pod = spec["template"]["spec"]
    problems = []
    if spec["replicas"] < 2:
        problems.append("fewer than 2 replicas")
    if not pod.get("securityContext", {}).get("runAsNonRoot"):
        problems.append("may run as root")
    for c in pod["containers"]:
        if "@sha256:" not in c["image"]:
            problems.append("image not pinned to a digest")
        if not c.get("resources", {}).get("limits"):
            problems.append("no resource limits")
        if "readinessProbe" not in c:
            problems.append("no readiness probe")
    if problems:
        return False, ", ".join(problems)
    return True, "non-root, pinned by digest, resource limits, readiness probe, 2 or more replicas"


def secrets_gate(manifests):
    env = [e for c in manifests["Deployment"]["spec"]["template"]["spec"]["containers"] for e in c.get("env", [])]
    literal = [e["name"] for e in env if "value" in e and any(w in e["name"].upper() for w in SECRET_WORDS)]
    if literal:
        return False, f"{', '.join(literal)} is written in the manifest; move it to the secrets manager"
    refs = [e["name"] for e in env if "valueFrom" in e]
    return True, f"{', '.join(refs) or 'no secrets'} read from the secrets manager"


def budget_gate(release, service):
    left = budget_left(*service["30d"], service["slo"])
    text = f"{left:.0%} of the 30 day error budget left"
    if left > 0:
        return True, text
    if release["kind"] == "reliability fix":
        return True, f"{text}; reliability fixes may still ship"
    return False, f"{text}; features are frozen until it recovers"


def canary_verdict(c):
    max_error = max(c["stable_error"] * 2, 0.005)
    max_p95 = c["stable_p95"] * 1.25
    checks = [
        ("error rate", f"{c['canary_error']:.2%}", f"at most {max_error:.2%}", c["canary_error"] <= max_error),
        ("p95 latency", f"{c['canary_p95']} ms", f"at most {max_p95:.0f} ms", c["canary_p95"] <= max_p95),
    ]
    return [dict(zip(("metric", "canary", "limit", "ok"), row, strict=True)) for row in checks]


def drill(replica_lag_s, standby_warm):
    steps = [
        ("Alarm fires and on-call acknowledges", 3),
        ("Incident lead declares a region failover", 5),
        ("Promote the standby database", 6),
        ("Scale up the standby cluster", 4 if standby_warm else 26),
        ("Point DNS at the standby region", 2),
        ("Check load booking, driver updates and container feed", 6),
    ]
    rto = sum(m for _, m in steps)
    rpo = round(replica_lag_s / 60, 1)
    return {
        "steps": [{"step": s, "minutes": m} for s, m in steps],
        "rto_min": rto, "rto_target_min": RTO_TARGET_MIN, "rto_ok": rto <= RTO_TARGET_MIN,
        "rpo_min": rpo, "rpo_target_min": RPO_TARGET_MIN, "rpo_ok": rpo <= RPO_TARGET_MIN,
    }


class Desk:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            data = copy.deepcopy(PLATFORM)
            self.services = data["services"]
            self.releases = {r["id"]: r | {"status": "waiting", "gates": [], "analysis": [], "log": []}
                             for r in data["releases"]}
            self.incidents = []
            self.evidence = []
            self.drills = []

    def record(self, control, what):
        self.evidence.append({"n": len(self.evidence) + 1, "at": datetime.now(UTC).isoformat(timespec="seconds"),
                              "control": control, "what": what})

    def release(self, release_id):
        if release_id not in self.releases:
            raise KeyError(release_id)
        return self.releases[release_id]

    def check(self, release_id):
        with self.lock:
            r = self.release(release_id)
            if r["status"] in ("shipped", "rolled back"):
                raise Refused(f"{release_id} has already been {r['status']}")
            m = rendered(release_id)
            results = [
                ("Image scan", "SOC 2 CC7.1", scan_gate(r)),
                ("Manifest policy", "SOC 2 CC8.1", policy_gate(m)),
                ("Secrets", "SOC 2 CC6.1", secrets_gate(m)),
                ("Error budget", "SOC 2 CC8.1", budget_gate(r, self.services[r["service"]])),
            ]
            r["gates"] = [{"name": n, "ok": ok, "detail": d} for n, _, (ok, d) in results]
            r["status"] = "ready" if all(g["ok"] for g in r["gates"]) else "blocked"
            for name, control, (ok, detail) in results:
                self.record(control, f"{release_id} {name}: {'passed' if ok else 'BLOCKED'}. {detail}")

    def deploy(self, release_id):
        with self.lock:
            r = self.release(release_id)
            if r["status"] != "ready":
                raise Refused(f"{release_id} is {r['status']}; only a release that passed its checks can deploy")
            gate_ok, detail = budget_gate(r, self.services[r["service"]])
            if not gate_ok:
                r["status"] = "blocked"
                raise Refused(detail)
            c, s = r["canary"], self.services[r["service"]]
            image = rendered(release_id)["Deployment"]["spec"]["template"]["spec"]["containers"][0]["image"]
            r["analysis"] = canary_verdict(c)
            failed = [a["metric"] for a in r["analysis"] if not a["ok"]]
            r["log"] = [f"Git: desired image set to {image.split('/')[-1][:48]}",
                        "Argo CD: out of sync, syncing", f"Canary: 10% of traffic, {c['requests']} requests"]
            bad = round(c["requests"] * c["canary_error"])
            for window in ("1h", "6h", "30d"):
                s[window] = [s[window][0] + c["requests"], s[window][1] + bad]
            if failed:
                r["status"] = "rolled back"
                r["log"] += [f"Analysis failed on {' and '.join(failed)}", "Git: change reverted, Argo CD synced back"]
                self.incidents.append({
                    "id": f"INC-{len(self.incidents) + 1}", "release": release_id, "service": r["service"],
                    "open": True, "note": "",
                    "summary": f"{release_id} canary failed on {' and '.join(failed)}; {bad} requests affected",
                })
                self.record("SOC 2 CC7.4", f"{release_id} rolled back automatically; incident opened")
            else:
                r["status"] = "shipped"
                r["log"] += ["Analysis passed", "Rollout: 100% of traffic"]
                s.update(copy.deepcopy(r.get("after", {})))
                self.record("SOC 2 CC8.1", f"{release_id} shipped to production after canary analysis")

    def close_incident(self, incident_id, note):
        with self.lock:
            inc = next((i for i in self.incidents if i["id"] == incident_id), None)
            if inc is None:
                raise KeyError(incident_id)
            if not inc["open"]:
                raise Refused(f"{incident_id} is already closed")
            if len(note.strip()) < 10:
                raise Refused("write at least 10 characters on the cause and the fix before closing")
            inc.update(open=False, note=note.strip())
            self.record("SOC 2 CC7.4", f"{incident_id} closed: {note.strip()}")

    def run_drill(self, replica_lag_s, standby_warm):
        with self.lock:
            result = drill(replica_lag_s, standby_warm)
            self.drills.append(result)
            verdict = "met" if result["rto_ok"] and result["rpo_ok"] else "MISSED"
            self.record("SOC 2 A1.3", f"Failover drill: targets {verdict}. Recovery {result['rto_min']} min, "
                                      f"data at risk {result['rpo_min']} min")
            return result

    def state(self):
        with self.lock:
            services = []
            for name, s in self.services.items():
                b1, b6 = (burn_rate(*s[w], s["slo"]) for w in ("1h", "6h"))
                services.append({"name": name, "label": s["label"], "sli": s["sli"], "slo": s["slo"],
                                 "current": 1 - s["30d"][1] / s["30d"][0], "budget_left": budget_left(*s["30d"], s["slo"]),
                                 "burn_1h": b1, "burn_6h": b6, "alert": alert_level(b1, b6)})
            return copy.deepcopy({"services": services, "releases": list(self.releases.values()),
                                  "incidents": self.incidents, "evidence": self.evidence, "drills": self.drills})
