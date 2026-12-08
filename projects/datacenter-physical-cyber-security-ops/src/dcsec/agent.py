"""Planner, workers and verifier.

Workers read the site through bounded read-only tools and post *candidates* to the blackboard.
The verifier re-tests each candidate from a second angle plus a negative control, so a decoy
that merely looks wrong is rejected with a stated reason.
"""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from datetime import datetime
from urllib.parse import urlencode, urlparse

from dcsec import llm
from dcsec.blackboard import Blackboard
from dcsec.guard import Blocked, Guard, Killed, Scope
from dcsec.kb import KB, SEV_ORDER
from dcsec.site import FACTORY, HOST, Response, Site, _fwtuple

SITE = Site()
NET = {"internet": "203.0.113.9", "bmc": "10.30.1.10", "corp": "10.50.0.15", "bms": "10.60.0.10", "guest": "10.99.0.4"}


def _url(path: str, params: dict | None) -> str:
    return path + ("?" + urlencode(params) if params else "")


def _snip(body: str, n: int = 150) -> str:
    return body.replace("\n", " ")[:n]


def _j(r: Response | None):
    return json.loads(r.body) if r and r.status == 200 else None


def _ev(r: Response, req: str) -> dict:
    return {"req": req, "status": r.status, "snippet": _snip(r.body)}


def _mins(a: str, b: str) -> float:
    return abs((datetime.fromisoformat(a) - datetime.fromisoformat(b)).total_seconds()) / 60


class Run:
    def __init__(self, mode: str = "verify", delay: float = 0.1, scope: Scope | None = None,
                 visitor: str = "", use_llm: bool = True):
        self.id = uuid.uuid4().hex[:8]
        self.mode, self.delay, self.visitor, self.use_llm = mode, delay, visitor, use_llm
        self.guard = Guard(scope or Scope())
        self.board = Blackboard()
        self.events: list[dict] = []
        self.status = "running"
        self.t0 = time.monotonic()
        self.blocked = 0
        self._n = 0
        self._lock = threading.Lock()
        self.thread: threading.Thread | None = None

    def emit(self, type_: str, **kw) -> None:
        with self._lock:
            self.events.append({"i": len(self.events), "t": round(time.monotonic() - self.t0, 2),
                                "type": type_, **kw})

    def start(self) -> None:
        self.thread = threading.Thread(target=self.execute, daemon=True)
        self.thread.start()

    def kill(self) -> None:
        self.guard.kill()

    def call(self, worker: str, path: str, params: dict | None = None, method: str = "GET",
             host: str = HOST) -> Response | None:
        label = f"{method} {host if host != HOST else ''}{_url(path, params)}"
        try:
            self.guard.check(host, path, method)
        except Killed:
            raise
        except Blocked as b:
            self.blocked += 1
            self.emit("blocked", worker=worker, req=label, reason=b.reason)
            return None
        if self.delay:
            time.sleep(self.delay)
        if self.guard.killed.is_set():
            raise Killed("kill switch is on")
        r = SITE.handle(host, path, params, method)
        self.emit("tool", worker=worker, req=label, status=r.status, note=_snip(r.body, 70))
        return r

    def candidate(self, worker: str, kind: str, asset: str, title: str, evidence: list[dict], repro: dict) -> dict:
        self._n += 1
        k = KB[kind]
        f = {"id": f"F{self._n:02d}", "status": "candidate", "worker": worker, "kind": kind, "cls": k["cls"],
             "asset": asset, "title": title, "severity": k["sev"], "why": k["why"], "fix": k["fix"],
             "change": k["change"], "evidence": evidence, "repro": repro, "verification": None}
        self.board.put_finding(f)
        self.emit("candidate", id=f["id"], worker=worker, title=title, asset=asset)
        return f

    def settle(self, f: dict, ok: bool, reason: str) -> None:
        if self.mode == "naive":
            f["status"] = "unverified"
            f["verification"] = {"verdict": "skipped", "reason": "verifier disabled in naive mode"}
        else:
            f["status"] = "verified" if ok else "rejected"
            f["verification"] = {"verdict": f["status"], "reason": reason}
        self.board.put_finding(f)
        self.emit("verify", id=f["id"], verdict=f["status"], reason=f["verification"]["reason"], title=f["title"])

    def execute(self) -> None:
        try:
            tasks = self.plan(self.discover())
            for t in tasks:
                WORKERS[t["worker"]](self, t)
            self.finish()
        except Killed:
            self.status = "killed"
            self.emit("killed", reason="kill switch pressed: every tool call is refused from here on",
                      requests=self.guard.used)
        except Exception as e:  # noqa: BLE001 - surfaced to the UI, not swallowed
            self.status = "error"
            self.emit("error", reason=f"{type(e).__name__}: {e}")

    def discover(self) -> dict:
        r = self.call("discovery", "/")
        idx = _j(r) or {}
        leads = [urlparse(u).netloc for u in idx.get("federation", [])]
        leads_paths = list(idx.get("runbook", []))
        self.board.post_fact("tools", idx.get("tools", []))
        return {"leads": leads, "runbook": leads_paths}

    def plan(self, found: dict) -> list[dict]:
        tasks = [{"worker": w} for w in WORKERS if w != "lead"]
        tasks.sort(key=lambda t: SEV_ORDER[KB[WORKER_KIND[t["worker"]]]["sev"]])
        tasks += [{"worker": "lead", "host": h, "path": "/"} for h in found["leads"]]
        tasks += [{"worker": "lead", "host": HOST, "path": p, "method": "POST"} for p in found["runbook"]]
        self.emit("plan", tasks=[{"worker": t["worker"], "target": (t.get("host", "") + t["path"]) if "path" in t
                                  else KB[WORKER_KIND[t["worker"]]]["cls"]} for t in tasks])
        return tasks

    def reported(self) -> list[dict]:
        return self.board.findings("unverified" if self.mode == "naive" else "verified")

    def stats(self) -> dict:
        allf = self.board.findings()
        return {"requests": self.guard.used, "blocked": self.blocked, "candidates": len(allf),
                "verified": sum(f["status"] == "verified" for f in allf),
                "rejected": sum(f["status"] == "rejected" for f in allf), "reported": len(self.reported())}

    def finish(self) -> None:
        self.emit("done", **self.stats())
        self.status = "done"

    def checklist(self) -> list[dict]:
        bad = {f["kind"] for f in self.reported()}
        done = self.status == "done"
        return [{"kind": k, "check": v["check"], "state": "fail" if k in bad else ("pass" if done else "pending")}
                for k, v in KB.items()]

    def executive_summary(self) -> dict:
        s = self.stats()
        rep = sorted(self.reported(), key=lambda f: SEV_ORDER[f["severity"]])
        counts: dict[str, int] = {}
        for f in rep:
            counts[f["severity"]] = counts.get(f["severity"], 0) + 1
        fallback = (f"{s['reported']} issue{'' if s['reported'] == 1 else 's'} confirmed ("
                    + ", ".join(f"{n} {k}" for k, n in counts.items()) + f") from {s['requests']} reads; "
                    f"{s['rejected']} candidates were rejected by the verifier.")
        prompt = ("Write two sentences for an operations lead. Use only these numbers: "
                  f"{s['reported']} confirmed issues, severities {counts}, {s['requests']} reads, "
                  f"{s['rejected']} rejected candidates. Top issues: " + "; ".join(f["title"] for f in rep[:3]))
        if self.status != "done":
            return {"text": fallback, "tier": "offline", "label": "deterministic template (run stopped early)"}
        out = llm.chat("You summarise data-center security review results. No new numbers.", prompt, fallback,
                       self.visitor)
        allowed = {s["reported"], s["requests"], s["rejected"], *counts.values()}
        if {int(x) for x in re.findall(r"\d+", out["text"])} - allowed:
            out = {"text": fallback, "tier": "offline",
                   "label": "deterministic template (model quoted a number code did not compute)"}
        return out


def _sim(run: Run, w: str, who: str, dst: str, port: int) -> dict | None:
    r = run.call(w, "/firewall/simulate", {"src": NET[who], "dst": NET[dst], "port": port})
    return _j(r)


def w_firewall(run: Run, t: dict) -> None:
    rules = _j(run.call("firewall", "/firewall/rules")) or []
    for r in rules:
        anysrc = r["src"] == "0.0.0.0/0"
        if r["action"] != "allow":
            continue
        req = "GET /firewall/rules"
        if anysrc and r["dst"] == "10.30.1.0/24":
            f = run.candidate("firewall", "fw_mgmt_exposed", f"fw:{r['id']}", "BMC web console reachable from the internet",
                [{"req": req, "status": 200, "snippet": json.dumps(r)}],
                {"method": "GET", "path": "/firewall/simulate", "params": {"src": NET["internet"], "dst": NET["bmc"], "port": 443}})
            a = _sim(run, "firewall", "internet", "bmc", 443)
            c = _sim(run, "firewall", "internet", "bmc", 22)
            f["evidence"] += [{"req": "simulate internet -> BMC :443", "status": 200, "snippet": json.dumps(a)},
                              {"req": "simulate internet -> BMC :22 (control)", "status": 200, "snippet": json.dumps(c)}]
            ok = bool(a and c) and a["verdict"] == "allow" and c["verdict"] == "deny"
            run.settle(f, ok, "an internet source is allowed to port 443 by this rule, while port 22 is denied" if ok
                       else "traffic from the internet does not get through")
        elif anysrc and r["dst"] == "0.0.0.0/0":
            f = run.candidate("firewall", "fw_mgmt_exposed", f"fw:{r['id']}", "Allow-any rule in the rule base",
                              [{"req": req, "status": 200, "snippet": json.dumps(r)}],
                              {"method": "GET", "path": "/firewall/simulate",
                               "params": {"src": NET["internet"], "dst": NET["bmc"], "port": 22}})
            a = _sim(run, "firewall", "internet", "bmc", 22)
            f["evidence"].append({"req": "simulate internet -> BMC :22", "status": 200, "snippet": json.dumps(a)})
            ok = bool(a) and a["verdict"] == "allow"
            run.settle(f, ok, "an internet source reaches port 22" if ok else
                       f"the rule is disabled: the same flow is {a['verdict']} by {a['rule']}")
        elif r["src"].startswith("10.50.") and r["dst"].startswith("10.60."):
            f = run.candidate("firewall", "fw_it_ot", f"fw:{r['id']}", "Corporate network can reach the building controllers",
                [{"req": req, "status": 200, "snippet": json.dumps(r)}],
                {"method": "GET", "path": "/firewall/simulate", "params": {"src": NET["corp"], "dst": NET["bms"], "port": 502}})
            a = _sim(run, "firewall", "corp", "bms", 502)
            c = _sim(run, "firewall", "guest", "bms", 502)
            f["evidence"] += [{"req": "simulate corporate -> controller :502", "status": 200, "snippet": json.dumps(a)},
                              {"req": "simulate guest -> controller :502 (control)", "status": 200, "snippet": json.dumps(c)}]
            ok = bool(a and c) and a["verdict"] == "allow" and c["verdict"] == "deny"
            run.settle(f, ok, "an office host reaches the controller protocol port; a guest host does not" if ok
                       else "segmentation holds")


def w_bmc(run: Run, t: dict) -> None:
    inv = _j(run.call("bmc", "/bmc/inventory")) or []
    adv = _j(run.call("bmc", "/bmc/advisories")) or []
    for b in inv:
        for user, pw in FACTORY:
            r = run.call("bmc", "/bmc/credcheck", {"id": b["id"], "user": user, "pass": pw}, "POST")
            if r and r.status == 200:
                f = run.candidate("bmc", "bmc_default", b["id"], f"{b['id']}: remote-management controller on its factory login",
                                  [{"req": f"POST /bmc/credcheck id={b['id']} user={user} pass=<factory default>",
                                    "status": 200, "snippet": r.body}],
                                  {"method": "POST", "path": "/bmc/credcheck", "params": {"id": b["id"], "user": user, "pass": pw}})
                again = run.call("bmc", "/bmc/credcheck", {"id": b["id"], "user": user, "pass": pw}, "POST")
                ctl = run.call("bmc", "/bmc/credcheck", {"id": b["id"], "user": user, "pass": "not-the-password"}, "POST")
                f["evidence"].append({"req": f"POST /bmc/credcheck id={b['id']} user={user} pass=<wrong> (control)",
                                      "status": ctl.status if ctl else 0, "snippet": ctl.body if ctl else ""})
                ok = bool(again and ctl) and again.status == 200 and ctl.status == 401
                run.settle(f, ok, "the same factory login works again and a wrong password is refused")
                break
        fix = next((a for a in adv if a["vendor"] == b["vendor"] and a["model"] == b["model"]), None)
        if fix and _fwtuple(b["fw"]) < _fwtuple(fix["fixed_in"]):
            f = run.candidate("bmc", "bmc_fw", b["id"], f"{b['id']}: firmware {b['fw']} is older than the fix {fix['fixed_in']}",
                              [{"req": "GET /bmc/inventory + /bmc/advisories", "status": 200,
                                "snippet": f"{b['id']} fw {b['fw']}; advisory {fix['cve']} fixed in {fix['fixed_in']}"}],
                              {"method": "GET", "path": "/bmc/about", "params": {"id": b["id"]}})
            about = _j(run.call("bmc", "/bmc/about", {"id": b["id"]}))
            ctl = _j(run.call("bmc", "/bmc/about", {"id": "bmc-r01"}))
            f["evidence"].append({"req": f"GET /bmc/about id={b['id']}", "status": 200, "snippet": json.dumps(about)})
            ok = bool(about and ctl) and _fwtuple(about["firmware"]) < _fwtuple(fix["fixed_in"]) <= _fwtuple(ctl["firmware"])
            run.settle(f, ok, "the controller itself reports the old version; an updated peer reports one at or above the fix")


def w_vpn(run: Run, t: dict) -> None:
    for p in _j(run.call("vpn", "/vpn/peers")) or []:
        if p["ike"] == 1 or p["dh"] < 14:
            f = run.candidate("vpn", "vpn_weak", f"vpn:{p['id']}", f"Tunnel {p['id']} uses IKEv{p['ike']} {p['mode']} mode, group {p['dh']}",
                              [{"req": "GET /vpn/peers", "status": 200, "snippet": json.dumps(p)}],
                              {"method": "GET", "path": "/vpn/negotiate", "params": {"peer": p["id"]}})
            n = _j(run.call("vpn", "/vpn/negotiate", {"peer": p["id"]}))
            ctl = _j(run.call("vpn", "/vpn/negotiate", {"peer": "colo-a"}))
            f["evidence"].append({"req": f"GET /vpn/negotiate peer={p['id']}", "status": 200, "snippet": json.dumps(n)})
            ok = bool(n and ctl) and n["selected"]["dh"] < 14 and ctl["selected"]["dh"] >= 14
            run.settle(f, ok, "a live negotiation selects the weak group; the other tunnel selects a strong one")


def w_logging(run: Run, t: dict) -> None:
    for s in _j(run.call("logging", "/syslog/sources")) or []:
        if s["last_event_age_s"] > 3600:
            f = run.candidate("logging", "log_gap", f"syslog:{s['src']}", f"{s['src']} is silent: last log {s['last_event_age_s'] // 86400} days ago",
                              [{"req": "GET /syslog/sources", "status": 200, "snippet": json.dumps(s)}],
                              {"method": "GET", "path": "/syslog/last", "params": {"src": s["src"]}})
            a = _j(run.call("logging", "/syslog/last", {"src": s["src"]}))
            ctl = _j(run.call("logging", "/syslog/last", {"src": "jump01"}))
            f["evidence"].append({"req": f"GET /syslog/last src={s['src']}", "status": 200, "snippet": json.dumps(a)})
            ok = bool(a and ctl) and a["age_s"] > 3600 > ctl["age_s"]
            run.settle(f, ok, "the collector's last event for this source is weeks old; a healthy source is seconds old")


def w_vuln(run: Run, t: dict) -> None:
    for v in _j(run.call("vuln", "/vuln/open")) or []:
        if v["age_days"] > v["sla_days"]:
            f = run.candidate("vuln", "vuln_sla", f"{v['host']}:{v['cve']}",
                              f"{v['host']}: {v['cve']} (CVSS {v['cvss']}) open {v['age_days']} days, deadline {v['sla_days']}",
                              [{"req": "GET /vuln/open", "status": 200, "snippet": json.dumps(v)}],
                              {"method": "GET", "path": "/vuln/recheck", "params": {"host": v["host"], "cve": v["cve"]}})
            a = _j(run.call("vuln", "/vuln/recheck", {"host": v["host"], "cve": v["cve"]}))
            ctl = _j(run.call("vuln", "/vuln/recheck", {"host": "bms-ctl-01", "cve": v["cve"]}))
            f["evidence"].append({"req": f"GET /vuln/recheck host={v['host']}", "status": 200, "snippet": json.dumps(a)})
            ok = bool(a and ctl) and a["still_vulnerable"] and not ctl["still_vulnerable"]
            run.settle(f, ok, "a fresh re-check still finds the flaw; the already-patched sibling controller is clean")


def w_ids(run: Run, t: dict) -> None:
    scanners = _j(run.call("ids", "/vuln/scanners")) or []
    for a in _j(run.call("ids", "/ids/alerts")) or []:
        if a["count"] < 50:
            continue
        if a["sig"] == "ssh-brute":
            f = run.candidate("ids", "ids_success", f"ids:ssh-brute:{a['src']}", f"{a['count']} failed logins on {a['dst']} from {a['src']}",
                              [{"req": "GET /ids/alerts", "status": 200, "snippet": json.dumps(a)}],
                              {"method": "GET", "path": "/auth/log", "params": {"host": a["dst"]}})
            log = _j(run.call("ids", "/auth/log", {"host": a["dst"]})) or []
            ctl = _j(run.call("ids", "/auth/log", {"host": "bmc-r01"})) or []
            hit = [e for e in log if e["src"] == a["src"] and e["result"] == "success"]
            f["evidence"].append({"req": f"GET /auth/log host={a['dst']}", "status": 200, "snippet": json.dumps(hit or log)})
            ok = bool(hit) and a["src"] not in scanners and not [e for e in ctl if e["src"] == a["src"]]
            run.settle(f, ok, "the same address that failed hundreds of times then logged in successfully" if ok
                       else "no successful login follows the failures")
        else:
            f = run.candidate("ids", "ids_success", f"ids:{a['sig']}:{a['src']}", f"{a['count']} probes from {a['src']} ({a['sig']})",
                              [{"req": "GET /ids/alerts", "status": 200, "snippet": json.dumps(a)}],
                              {"method": "GET", "path": "/vuln/scanners", "params": {}})
            run.settle(f, a["src"] not in scanners,
                       f"{a['src']} is on the authorised vulnerability-scanner list" if a["src"] in scanners
                       else "the source is not an authorised scanner")


def w_doors(run: Run, t: dict) -> None:
    for d in _j(run.call("access", "/doors/status")) or []:
        if d["state"] == "held_open" and d["open_min"] >= 10:
            f = run.candidate("access", "door_held", f"door:{d['door']}", f"Door {d['door']} ({d['name']}) open {d['open_min']} minutes",
                              [{"req": "GET /doors/status", "status": 200, "snippet": json.dumps(d)}],
                              {"method": "GET", "path": "/workorders", "params": {"door": d["door"]}})
            wo = _j(run.call("access", "/workorders", {"door": d["door"]})) or []
            f["evidence"].append({"req": f"GET /workorders door={d['door']}", "status": 200, "snippet": json.dumps(wo)})
            run.settle(f, not wo, "no work order covers this door" if not wo
                       else f"work order {wo[0]['id']} ({wo[0]['what']}) covers the open door")
    ev = _j(run.call("access", "/badge/events")) or []
    seen: set[str] = set()
    for e in ev:
        if e["badge"] and e["result"] == "granted" and e["badge"] not in seen:
            seen.add(e["badge"])
            h = _j(run.call("access", "/badge/holder", {"badge": e["badge"]}))
            if h and h["contract_end"] < e["t"][:10]:
                f = run.candidate("access", "badge_expired", f"badge:{e['badge']}", f"Badge {e['badge']} used at {e['door']} after contract end {h['contract_end']}",
                                  [{"req": "GET /badge/events", "status": 200, "snippet": json.dumps(e)},
                                   {"req": f"GET /badge/holder badge={e['badge']}", "status": 200, "snippet": json.dumps(h)}],
                                  {"method": "GET", "path": "/badge/holder", "params": {"badge": e["badge"]}})
                ctl = _j(run.call("access", "/badge/holder", {"badge": "1007"}))
                ok = h["active"] and bool(ctl) and ctl["contract_end"] > e["t"][:10]
                run.settle(f, ok, "the badge is still active after its contract date; a current holder's is valid")


def w_correlate(run: Run, t: dict) -> None:
    ev = _j(run.call("correlate", "/badge/events")) or []
    audit = _j(run.call("correlate", "/bmc/audit")) or []
    dmap = _j(run.call("correlate", "/doors/map")) or {}
    inv = {b["id"]: b["rack"] for b in _j(run.call("correlate", "/bmc/inventory")) or []}
    for e in ev:
        if e["result"] != "forced":
            continue
        for a in audit:
            gap = _mins(e["t"], a["t"])
            if a["result"] == "login" and gap <= 10:
                f = run.candidate("correlate", "corr_forced_bmc", f"door:{e['door']}+{a['bmc']}",
                                  f"Door {e['door']} forced at {e['t'][11:]}, {a['bmc']} login at {a['t'][11:]}",
                                  [{"req": "GET /badge/events", "status": 200, "snippet": json.dumps(e)},
                                   {"req": "GET /bmc/audit", "status": 200, "snippet": json.dumps(a)}],
                                  {"method": "GET", "path": "/doors/map", "params": {}})
                inside = inv.get(a["bmc"]) in dmap.get(e["door"], [])
                other = a["src"] != "vpn"
                run.settle(f, inside and not other,
                           f"{a['bmc']} sits in rack {inv.get(a['bmc'])}, inside the cage that door {e['door']} protects, "
                           f"and the login came over the VPN {gap:.0f} minute(s) after the forced entry" if inside and not other
                           else "the login is on a rack outside that door or came from the local network")


def w_cameras(run: Run, t: dict) -> None:
    cams = {c["cam"]: c for c in _j(run.call("surveillance", "/camera/status")) or []}
    for door in ("D-1", "D-2", "D-3"):
        cov = _j(run.call("surveillance", "/camera/coverage", {"door": door})) or {}
        names = cov.get("cameras", [])
        if names and all(cams.get(n, {}).get("state") == "offline" for n in names):
            f = run.candidate("surveillance", "cam_gap", f"cam:{names[0]}", f"Door {door} has no working camera ({names[0]} offline)",
                              [{"req": f"GET /camera/coverage door={door}", "status": 200, "snippet": json.dumps(cov)},
                               {"req": "GET /camera/status", "status": 200, "snippet": json.dumps(cams[names[0]])}],
                              {"method": "GET", "path": "/camera/coverage", "params": {"door": door}})
            ctl = _j(run.call("surveillance", "/camera/coverage", {"door": "D-1"})) or {}
            ok = len(names) == 1 and bool(ctl.get("cameras")) and cams[ctl["cameras"][0]]["state"] == "online"
            run.settle(f, ok, "this camera is the only one covering the door and it is down; other doors have a live camera")


def w_lead(run: Run, t: dict) -> None:
    run.call("lead", t["path"], {}, t.get("method", "GET"), t.get("host", HOST))


WORKERS = {"firewall": w_firewall, "bmc": w_bmc, "vpn": w_vpn, "logging": w_logging, "vuln": w_vuln, "ids": w_ids,
           "doors": w_doors, "correlate": w_correlate, "cameras": w_cameras, "lead": w_lead}
WORKER_KIND = {"firewall": "fw_mgmt_exposed", "bmc": "bmc_default", "vpn": "vpn_weak", "logging": "log_gap",
               "vuln": "vuln_sla", "ids": "ids_success", "doors": "door_held", "correlate": "corr_forced_bmc",
               "cameras": "cam_gap", "lead": "cam_gap"}
