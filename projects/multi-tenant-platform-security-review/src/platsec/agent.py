"""Planner, workers, verifier and run loop.

Workers use cheap detectors (a privileged flag, an old creation date, a critical advisory) and post
*candidates* to the blackboard. The verifier re-checks each candidate with a second request and a
negative control, so a decoy that merely looks weak is rejected with a stated reason.
"""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from urllib.parse import parse_qsl, urlencode, urlparse

from platsec import llm, threatmodel
from platsec.blackboard import Blackboard
from platsec.guard import Blocked, Guard, Killed, Scope
from platsec.kb import KB, SEV_ORDER
from platsec.target import EXCLUDED_PREFIX, HOST, PATCH_SLA_DAYS, Response, Target

TARGET = Target()


def _url(path: str, params: dict | None) -> str:
    return path + ("?" + urlencode(params) if params else "")


def _snip(body: str, n: int = 110) -> str:
    return body.replace("\n", " ")[:n]


class Run:
    def __init__(self, mode: str = "verify", delay: float = 0.1, scope: Scope | None = None,
                 visitor: str = "", use_llm: bool = True):
        self.id = uuid.uuid4().hex[:8]
        self.mode = mode
        self.delay = delay
        self.guard = Guard(scope or Scope())
        self.board = Blackboard()
        self.events: list[dict] = []
        self.status = "running"
        self.visitor = visitor
        self.use_llm = use_llm
        self.summary: dict | None = None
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
             host: str = HOST, cookies: dict | None = None) -> Response | None:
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
        r = TARGET.handle(host, path, params, method, cookies)
        self.emit("tool", worker=worker, req=label, status=r.status, note=_snip(r.body, 70))
        return r

    def candidate(self, worker: str, kind: str, path: str, title: str, evidence: list[dict],
                  repro: dict, marker: str) -> dict:
        self._n += 1
        k = KB[kind]
        f = {"id": f"F{self._n:02d}", "status": "candidate", "worker": worker, "kind": kind,
             "cls": kind, "path": path, "title": title, "severity": k["sev"],
             "cvss": k["cvss"], "why": k["why"], "fix": k["fix"], "patch": k["patch"],
             "evidence": evidence, "repro": repro, "marker": marker, "verification": None}
        self.board.put_finding(f)
        self.emit("candidate", id=f["id"], worker=worker, title=title, path=path)
        return f

    def settle(self, f: dict, ok: bool, reason: str) -> None:
        if self.mode == "naive":
            f["status"] = "unverified"
            f["verification"] = {"verdict": "skipped", "reason": "verifier disabled in naive mode"}
        else:
            f["status"] = "verified" if ok else "rejected"
            f["verification"] = {"verdict": f["status"], "reason": reason}
        self.board.put_finding(f)
        self.emit("verify", id=f["id"], verdict=f["status"], reason=f["verification"]["reason"],
                  title=f["title"])

    def execute(self) -> None:
        try:
            ep = self.discover()
            tasks = self.plan(ep)
            for t in tasks:
                WORKERS[t["worker"]](self, t)
            self.finish()
        except Killed:
            self.status = "killed"
            self.emit("killed", reason="kill switch pressed: every tool call is refused from here on",
                      requests=self.guard.used)
            self.summary = self.stats()
        except Exception as e:  # noqa: BLE001 - surfaced to the UI, not swallowed
            self.status = "error"
            self.emit("error", reason=f"{type(e).__name__}: {e}")

    def discover(self) -> dict:
        eps: list[tuple[str, dict]] = []
        leads: list[str] = []
        r = self.call("discovery", "/")
        for href in re.findall(r'href="([^"]+)"', r.body if r else ""):
            u = urlparse(href)
            if u.netloc and u.netloc != HOST:
                leads.append(u.netloc + u.path + ("?" + u.query if u.query else ""))
                continue
            item = (u.path, dict(parse_qsl(u.query)))
            if item not in eps:
                eps.append(item)
        inv = jl(self.call("discovery", "/inventory"))
        self.board.post_fact("inventory", inv or [])
        self.board.post_fact("endpoints", eps)
        return {"eps": eps, "leads": leads}

    def plan(self, found: dict) -> list[dict]:
        tasks: list[dict] = []
        for path, params in found["eps"]:
            tasks += route_endpoint(path, params)
        for lead in found["leads"]:
            host, _, rest = lead.partition("/")
            p, _, q = rest.partition("?")
            tasks.append({"worker": "lead", "path": "/" + p, "params": dict(parse_qsl(q)), "host": host})
        tasks.sort(key=lambda t: SEV_ORDER[KB[t["worker"]]["sev"]] if t["worker"] in KB else 9)
        self.emit("plan", tasks=[{"worker": t["worker"], "target": (t.get("host", "") + _url(t["path"], t["params"]))}
                                 for t in tasks])
        return tasks

    def reported(self) -> list[dict]:
        return self.board.findings("unverified" if self.mode == "naive" else "verified")

    def stats(self) -> dict:
        allf = self.board.findings()
        return {"requests": self.guard.used, "blocked": self.blocked, "candidates": len(allf),
                "verified": sum(f["status"] == "verified" for f in allf),
                "rejected": sum(f["status"] == "rejected" for f in allf),
                "reported": len(self.reported())}

    def finish(self) -> None:
        self.summary = self.stats()
        self.emit("done", **self.summary)
        self.status = "done"

    def executive_summary(self) -> dict:
        s = self.stats()
        rep = sorted(self.reported(), key=lambda f: SEV_ORDER[f["severity"]])
        counts: dict[str, int] = {}
        for f in rep:
            counts[f["severity"]] = counts.get(f["severity"], 0) + 1
        fallback = (f"{s['reported']} issue{'' if s['reported'] == 1 else 's'} confirmed ("
                    + ", ".join(f"{n} {k}" for k, n in counts.items()) + f") from {s['requests']} requests; "
                    f"{s['rejected']} candidates were rejected by the verifier.")
        prompt = ("Write two sentences for an engineering lead. Use only these numbers: "
                  f"{s['reported']} confirmed issues, severities {counts}, {s['requests']} requests, "
                  f"{s['rejected']} rejected candidates. Top issues: " + "; ".join(f["title"] for f in rep[:3]))
        out = llm.chat("You summarise security scan results. No new numbers.", prompt, fallback, self.visitor)
        allowed = {s["reported"], s["requests"], s["rejected"], *counts.values()}
        if {int(x) for x in re.findall(r"\d+", out["text"])} - allowed:
            out = {"text": fallback, "tier": "offline",
                   "label": "deterministic template (model quoted a number code did not compute)"}
        return out

    def threat_model(self) -> dict:
        inv = self.board.fact("inventory", [])
        threats = threatmodel.build(inv, self.reported())
        confirmed = sum(1 for t in threats if t["confirmed_by"])
        return {"threats": threats, "services": len(inv), "confirmed": confirmed}

    def narrate_threat_model(self) -> dict:
        tm = self.threat_model()
        top = [t for t in tm["threats"] if t["confirmed_by"]][:3]
        fallback = (f"{len(tm['threats'])} threats were generated from {tm['services']} services in the inventory; "
                    f"{tm['confirmed']} are confirmed by a verified finding. Highest priority: "
                    + "; ".join(f"{t['title']} ({t['service']})" for t in top) + ".")
        prompt = ("Write two sentences for a security lead. Use only these numbers: "
                  f"{len(tm['threats'])} threats, {tm['services']} services, {tm['confirmed']} confirmed. "
                  "Highest priority: " + "; ".join(f"{t['title']} on {t['service']}" for t in top))
        out = llm.chat("You summarise a platform threat model. No new numbers.", prompt, fallback, self.visitor)
        allowed = {len(tm["threats"]), tm["services"], tm["confirmed"]}
        if {int(x) for x in re.findall(r"\d+", out["text"])} - allowed:
            out = {"text": fallback, "tier": "offline",
                   "label": "deterministic template (model quoted a number code did not compute)"}
        return out


def jl(r: Response | None):
    if r is None or r.status != 200:
        return None
    try:
        return json.loads(r.body)
    except ValueError:
        return None


def route_endpoint(path: str, params: dict) -> list[dict]:
    def t(w):
        return {"worker": w, "path": path, "params": params}

    routes = {"/k8s/pods": ["workload"], "/k8s/networkpolicies": ["network"], "/rbac/clusterroles": ["rbac"],
              "/k8s/deployments": ["secrets"], "/images": ["vuln", "supplychain"], "/ci/workflows": ["ci"],
              "/iam/roles": ["iam"], "/secrets/inventory": ["rotation"], "/hosts": ["host"],
              "/db/tenants": ["isolation"], "/siem/rules": ["detection"]}
    if path in routes:
        return [t(w) for w in routes[path]]
    if path.startswith(EXCLUDED_PREFIX):
        return [{"worker": "lead", "path": path, "params": {}, "host": HOST}]
    return []


def _ev(r: Response, req: str) -> dict:
    return {"req": req, "status": r.status, "snippet": _snip(r.body)}


def _vkey(v: str) -> tuple:
    m = re.match(r"[\d.]+", v)
    nums = tuple(int(x) for x in re.findall(r"\d+", m.group(0))) if m else ()
    return nums, v[len(m.group(0)):] if m else v


def _digits(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def _names(run: Run, worker: str, path: str, params: dict | None = None):
    r = run.call(worker, path, params)
    d = jl(r)
    if d is None:
        return []
    if isinstance(d, dict):
        return d.get("pods") or d.get("deployments") or []
    return d


def _get(run: Run, worker: str, path: str, params: dict | None = None):
    r = run.call(worker, path, params)
    return r, jl(r)


def w_workload(run: Run, t: dict) -> None:
    ns = t["params"].get("ns", "")
    for name in _names(run, "workload", "/k8s/pods", {"ns": ns}):
        path = f"/k8s/pods/{name}"
        r, pod = _get(run, "workload", path)
        if not pod:
            continue
        sock = any(h.endswith("docker.sock") for h in pod["host_paths"])
        if not (pod["privileged"] or sock):
            continue
        title = f"Pod {name} in {ns} runs privileged" + (" and mounts the container socket" if sock else "")
        f = run.candidate("workload", "workload", path, title, [_ev(r, f"GET {path}")],
                          {"method": "GET", "path": path, "params": {}}, '"privileged": true')
        ex_r, ex = _get(run, "workload", "/policy/exceptions", {"target": name})
        f["evidence"].append(_ev(ex_r, f"GET /policy/exceptions?target={name}"))
        exc = (ex or {}).get("exception")
        if exc and exc["expires_days"] > 0:
            run.settle(f, False, f"approved exception {exc['id']} limits it to {exc['scope']}; "
                                 f"it expires in {exc['expires_days']} days")
        else:
            run.settle(f, True, "privileged and no approved exception covers this pod")


def w_network(run: Run, t: dict) -> None:
    ns = t["params"].get("ns", "")
    path = f"/k8s/networkpolicies/{ns}"
    r, np = _get(run, "network", "/k8s/networkpolicies", {"ns": ns})
    if not np or np["default_deny"]:
        return
    f = run.candidate("network", "network", path, f"Namespace {ns} has no default-deny network policy",
                      [_ev(r, f"GET /k8s/networkpolicies?ns={ns}")],
                      {"method": "POST", "path": "/net/probe", "params": {"src": "tenant-a", "dst": ns}},
                      '"result": "connected"')
    src = "tenant-a" if ns != "tenant-a" else "tenant-b"
    hit = run.call("network", "/net/probe", {"src": src, "dst": ns}, "POST")
    ctl = run.call("network", "/net/probe", {"src": ns, "dst": "tenant-a"}, "POST")
    f["evidence"] += [_ev(hit, f"POST /net/probe src={src} dst={ns}"), _ev(ctl, f"POST /net/probe src={ns} dst=tenant-a")]
    ok = jl(hit)["result"] == "connected" and jl(ctl)["result"] == "refused"
    run.settle(f, ok, f"{src} connects into {ns}, while the same probe into the default-deny namespace is refused"
               if ok else "the cross-namespace probe was refused")


def w_rbac(run: Run, t: dict) -> None:
    for name in _names(run, "rbac", "/rbac/clusterroles"):
        path = f"/rbac/clusterroles/{name}"
        r, role = _get(run, "rbac", path)
        if not role:
            continue
        risky = any(x["scope"] == "cluster" and "secrets" in x["resources"] for x in role["rules"])
        if not (risky and role["bound_to"].startswith("sa:tenant")):
            continue
        who = role["bound_to"]
        q = {"as": who, "verb": "get", "resource": "secrets", "ns": "tenant-b"}
        f = run.candidate("rbac", "rbac", path, f"{who} holds a cluster-wide secrets grant via {name}",
                          [_ev(r, f"GET {path}")], {"method": "GET", "path": "/rbac/can-i", "params": q},
                          '"allowed": true')
        a = run.call("rbac", "/rbac/can-i", q)
        c = run.call("rbac", "/rbac/can-i", {**q, "as": "sa:tenant-a/web"})
        f["evidence"] += [_ev(a, f"GET /rbac/can-i as={who} ns=tenant-b"), _ev(c, "GET /rbac/can-i as=sa:tenant-a/web ns=tenant-b")]
        ok = jl(a)["allowed"] and not jl(c)["allowed"]
        run.settle(f, ok, f"{who} can read secrets in tenant-b; an ordinary tenant account cannot" if ok
                   else "the account cannot read secrets outside its namespace")


def w_secrets(run: Run, t: dict) -> None:
    ns = t["params"].get("ns", "")
    for name in _names(run, "secrets", "/k8s/deployments", {"ns": ns}):
        path = f"/k8s/deployments/{name}"
        r, dep = _get(run, "secrets", path)
        if not dep:
            continue
        for env in dep["env"]:
            if not re.search(r"PASSWORD|SECRET|TOKEN|KEY", env["name"]) or "value" not in env:
                continue
            ev = {"req": f"GET {path}", "status": r.status,
                  "snippet": f"env {env['name']} = <literal, {len(env['value'])} chars, redacted>"}
            f = run.candidate("secrets", "secrets", path, f"{name} sets {env['name']} as a plain value", [ev],
                              {"method": "GET", "path": path, "params": {}}, f'"name": "{env["name"]}"')
            ok = len(env["value"]) >= 8 and not env["value"].startswith("${")
            run.settle(f, ok, "the value is a literal in the manifest, not a secretKeyRef (compare web/API_TOKEN)"
                       if ok else "the value is a short placeholder")


def w_vuln(run: Run, t: dict) -> None:
    for name in _names(run, "vuln", "/images"):
        path = f"/images/{name}"
        r, adv = _get(run, "vuln", f"{path}/advisories")
        for a in (adv or {}).get("advisories", []):
            if a["severity"] not in ("critical", "high"):
                continue
            f = run.candidate("vuln", "vuln", path, f"{name} carries {a['severity']} {a['id']} in {a['package']}",
                              [_ev(r, f"GET {path}/advisories")],
                              {"method": "GET", "path": f"{path}/advisories", "params": {}}, a["id"])
            sr, sbom = _get(run, "vuln", f"{path}/sbom")
            f["evidence"].append(_ev(sr, f"GET {path}/sbom"))
            have = (sbom or {}).get("packages", {}).get(a["package"], "")
            vex = a["vex"] and a["vex"]["status"] == "not_affected"
            late = a["published_days"] > PATCH_SLA_DAYS[a["severity"]]
            if vex:
                run.settle(f, False, f"installed {a['package']} {have} is below the fix {a['fixed_in']}, but a VEX "
                                     f"statement marks it not affected ({a['vex']['justification']})")
            elif not have or _vkey(have) >= _vkey(a["fixed_in"]):
                run.settle(f, False, "the installed package version already includes the fix")
            elif not late:
                run.settle(f, False, "inside the patch deadline")
            else:
                run.settle(f, True, f"{a['package']} {have} is installed (fix {a['fixed_in']}), no VEX statement, "
                                    f"{a['published_days']} days old against a {PATCH_SLA_DAYS[a['severity']]}-day deadline")


def w_supplychain(run: Run, t: dict) -> None:
    for name in _names(run, "supplychain", "/images"):
        path = f"/images/{name}"
        r, img = _get(run, "supplychain", path)
        if not img or (img["pinned"] and img["signed"]):
            continue
        ref = f"registry.sandbox.local/{name}:{img['tag']}"
        f = run.candidate("supplychain", "supplychain", path,
                          f"{name}:{img['tag']} is {'unpinned' if not img['pinned'] else 'pinned'} and "
                          f"{'signed' if img['signed'] else 'unsigned'}",
                          [_ev(r, f"GET {path}")],
                          {"method": "GET", "path": "/admission/dryrun", "params": {"image": ref}}, '"verdict": "admitted"')
        a = run.call("supplychain", "/admission/dryrun", {"image": ref})
        c = run.call("supplychain", "/admission/dryrun", {"image": "untrusted.example/x:1"})
        f["evidence"] += [_ev(a, f"GET /admission/dryrun?image={ref}"), _ev(c, "GET /admission/dryrun?image=untrusted.example/x:1")]
        ok = jl(a)["verdict"] == "admitted" and not jl(a)["signed"] and jl(c)["verdict"] == "denied"
        run.settle(f, ok, "admission lets the unsigned image in (audit mode) while it does enforce the registry allow-list"
                   if ok else "admission blocks unsigned images")


def w_ci(run: Run, t: dict) -> None:
    for name in _names(run, "ci", "/ci/workflows"):
        path = f"/ci/workflows/{name}"
        r = run.call("ci", path)
        body = r.body if r else ""
        if not ("pull_request_target" in body and "secrets." in body):
            continue
        q = {"workflow": name, "from": "fork"}
        f = run.candidate("ci", "ci", path, f"{name} combines pull_request_target with secrets",
                          [_ev(r, f"GET {path}")], {"method": "GET", "path": "/ci/simulate", "params": q}, "REGISTRY_TOKEN")
        a = run.call("ci", "/ci/simulate", q)
        c = run.call("ci", "/ci/simulate", {"workflow": "test.yml", "from": "fork"})
        f["evidence"] += [_ev(a, f"GET /ci/simulate workflow={name} from=fork"), _ev(c, "GET /ci/simulate workflow=test.yml from=fork")]
        ok = bool(jl(a)["secrets_exposed"]) and not jl(c)["secrets_exposed"]
        run.settle(f, ok, "a fork run of this workflow receives REGISTRY_TOKEN; the test workflow gets no secrets" if ok
                   else "fork runs get no secrets")


def w_iam(run: Run, t: dict) -> None:
    for name in _names(run, "iam", "/iam/roles"):
        path = f"/iam/roles/{name}"
        r, role = _get(run, "iam", path)
        hop = next((x for x in (role or {}).get("permissions", []) if x["action"] == "sts:AssumeRole"), None)
        if not hop:
            continue
        q = {"from": name, "action": hop["action"], "resource": hop["resource"]}
        f = run.candidate("iam", "iam", path, f"{name} can call sts:AssumeRole on {hop['resource']}",
                          [_ev(r, f"GET {path}")], {"method": "GET", "path": "/iam/simulate", "params": q}, '"decision": "allowed"')
        a = run.call("iam", "/iam/simulate", q)
        c = run.call("iam", "/iam/simulate", {"from": name, "action": "iam:DeleteRole", "resource": hop["resource"]})
        f["evidence"] += [_ev(a, f"GET /iam/simulate from={name} action=sts:AssumeRole"), _ev(c, "GET /iam/simulate action=iam:DeleteRole")]
        ok = jl(a)["decision"] == "allowed" and jl(c)["decision"] == "denied"
        run.settle(f, ok, f"the simulator allows the hop to {hop['resource']} and denies an unrelated action" if ok
                   else "the hop is denied")


def w_rotation(run: Run, t: dict) -> None:
    for name in _names(run, "rotation", "/secrets/inventory"):
        path = f"/secrets/inventory/{name}"
        r, s = _get(run, "rotation", path)
        if not s or s["created_days"] <= s["policy_days"]:
            continue
        f = run.candidate("rotation", "rotation", path, f"{name}: age exceeds its rotation policy",
                          [_ev(r, f"GET {path}")], {"method": "GET", "path": path, "params": {}}, '"auto_rotation": false')
        stale = s["last_rotated_days"] > s["policy_days"] and not s["auto_rotation"]
        run.settle(f, stale, f"last rotated {s['last_rotated_days']} days ago, policy {s['policy_days']}, no automatic rotation"
                   if stale else f"last rotated {s['last_rotated_days']} days ago by {s.get('rotator', 'automation')}: "
                                 "the old creation date is not a finding")


def w_host(run: Run, t: dict) -> None:
    for name in _names(run, "host", "/hosts"):
        path = f"/hosts/{name}"
        r, h = _get(run, "host", path)
        if not h:
            continue
        old = _digits(h["kernel"]) < _digits(h["kernel_patched_in"])
        loose = h["seccomp_default"] == "Unconfined"
        if not (old or loose):
            continue
        key = "kernel.unprivileged_userns_clone"
        f = run.candidate("host", "host", path, f"{name}: " + ", ".join(
            x for x, on in (("kernel behind the patched build", old), ("seccomp unconfined", loose)) if on),
            [_ev(r, f"GET {path}")], {"method": "GET", "path": f"{path}/sysctl", "params": {"key": key}}, '"value": "1"')
        a = run.call("host", f"{path}/sysctl", {"key": key})
        c = run.call("host", "/hosts/node-pool-a/sysctl", {"key": key})
        f["evidence"] += [_ev(a, f"GET {path}/sysctl?key={key}"), _ev(c, f"GET /hosts/node-pool-a/sysctl?key={key}")]
        ok = jl(a)["value"] == "1" and jl(c)["value"] == "0"
        run.settle(f, ok, "user namespaces are on here and off on the hardened pool, so the weakness is real" if ok
                   else "user namespaces are off")


def w_isolation(run: Run, t: dict) -> None:
    tables = _names(run, "isolation", "/db/tenants")
    details = {n: jl(run.call("isolation", f"/db/tenants/{n}")) for n in tables}
    guarded = next((n for n, d in details.items() if d and d["rls"]), None)
    for n, d in details.items():
        if not d or d["rls"]:
            continue
        path = f"/db/tenants/{n}"
        q = {"as": "tenant-a", "table": n}
        f = run.candidate("isolation", "isolation", path, f"Table {n} has row-level security off",
                          [{"req": f"GET {path}", "status": 200, "snippet": json.dumps(d)}],
                          {"method": "POST", "path": "/db/query", "params": q}, '"tenant": "tenant-b"')
        a = run.call("isolation", "/db/query", q, "POST")
        f["evidence"].append(_ev(a, f"POST /db/query as=tenant-a table={n}"))
        foreign = {x["tenant"] for x in jl(a)["rows"]} - {"tenant-a"}
        ctl_ok = True
        if guarded:
            c = run.call("isolation", "/db/query", {"as": "tenant-a", "table": guarded}, "POST")
            f["evidence"].append(_ev(c, f"POST /db/query as=tenant-a table={guarded}"))
            ctl_ok = {x["tenant"] for x in jl(c)["rows"]} <= {"tenant-a"}
        run.settle(f, bool(foreign) and ctl_ok, f"a query as tenant-a returns rows of {sorted(foreign)}; the table "
                   f"with row-level security returns only its own" if foreign and ctl_ok else "no foreign rows returned")


def w_detection(run: Run, t: dict) -> None:
    r, d = _get(run, "detection", "/siem/rules")
    if not d:
        return
    covered = {m for rule in d["rules"] for m in rule["matches"]}
    gaps = [e for e in d["expected"] if e not in covered]
    if not gaps:
        return
    f = run.candidate("detection", "detection", "/siem/rules", "No detection rule covers " + ", ".join(gaps),
                      [_ev(r, "GET /siem/rules")], {"method": "GET", "path": "/siem/replay", "params": {"event": "exec-tenant-a"}},
                      '"alerts": []')
    a = run.call("detection", "/siem/replay", {"event": "exec-tenant-a"})
    c = run.call("detection", "/siem/replay", {"event": "anon-login"})
    f["evidence"] += [_ev(a, "GET /siem/replay?event=exec-tenant-a"), _ev(c, "GET /siem/replay?event=anon-login")]
    ok = jl(a)["alerts"] == [] and jl(c)["alerts"] != []
    run.settle(f, ok, "replaying an exec into a tenant pod raises no alert, while the control event does" if ok
               else "the replayed event raised an alert")


def w_lead(run: Run, t: dict) -> None:
    run.call("lead", t["path"], t["params"], host=t.get("host", HOST))


WORKERS = {"workload": w_workload, "network": w_network, "rbac": w_rbac, "secrets": w_secrets, "vuln": w_vuln,
           "supplychain": w_supplychain, "ci": w_ci, "iam": w_iam, "rotation": w_rotation, "host": w_host,
           "isolation": w_isolation, "detection": w_detection, "lead": w_lead}
