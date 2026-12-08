"""Jenkins model -> Harness-style pipeline YAML. Unconvertible steps become a failing step marked MANUAL:<id>, never a silent skip."""

import re

import yaml

BUILTINS = [(r"\$\{?env\.(\w+)\}?", None), (r"\$\{?params\.(\w+)\}?", "<+pipeline.variables.{0}>"), (r"\$\{?(BUILD_NUMBER)\}?", "<+pipeline.sequenceId>"),
            (r"\$\{?(GIT_COMMIT)\}?", "<+codebase.commitSha>"), (r"\$\{?(BRANCH_NAME|GIT_BRANCH)\}?", "<+codebase.branch>")]
SCAN_GROUP = "Security scans (added)"
POST_STATUS = {"always": "All", "cleanup": "All", "failure": "Failure", "success": "Success", "unstable": "Failure", "changed": "All"}
NOTIFY_EVENT = {"failure": "PipelineFailed", "success": "PipelineSuccess", "always": "PipelineEnd", "cleanup": "PipelineEnd"}
MANUAL_MARK = "MANUAL:"


class _Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data) -> bool:
        return True


def _str_rep(d, s):
    return d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None)


_Dumper.add_representer(str, _str_rep)


def dump(d: dict) -> str:
    return yaml.dump(d, Dumper=_Dumper, sort_keys=False, default_flow_style=False, width=120)


def rewrite(cmd: str) -> str:
    for pat, repl in BUILTINS:
        cmd = re.sub(pat, (lambda m: "$" + m.group(1)) if repl is None else (lambda m, r=repl: r.format(*m.groups())), cmd)
    return cmd


def ident(name: str, used: set[str]) -> str:
    base = re.sub(r"\W+", "_", name).strip("_") or "step"
    base = base if base[0].isalpha() else "s_" + base
    i, out = 2, base
    while out in used:
        out, i = f"{base}_{i}", i + 1
    used.add(out)
    return out


def secret_refs(creds: list[dict]) -> dict[str, str]:
    out = {}
    for c in creds:
        if c["kind"] in ("usernamePassword", "usernameColonPassword") and len(c["vars"]) == 2:
            out[c["vars"][0]] = f'<+secrets.getValue("{c["id"]}_username")>'
            out[c["vars"][1]] = f'<+secrets.getValue("{c["id"]}_password")>'
        else:
            for v in c["vars"] or [c["id"].upper().replace("-", "_")]:
                out[v] = f'<+secrets.getValue("{c["id"]}")>'
    return out


def when_condition(w: dict) -> tuple[str, bool]:
    """Returns (condition, needs_manual)."""
    parts = []
    for b in w["branch"]:
        parts.append(f'<+codebase.branch> =~ "{b.replace("*", ".*")}"' if "*" in b else f'<+codebase.branch> == "{b}"')
    for b in w["negated"]:
        parts.append(f'<+codebase.branch> !~ "{b.replace("*", ".*")}"' if "*" in b else f'<+codebase.branch> != "{b}"')
    manual = bool(w["expression"] or w["other"] or w["environment"])
    if manual:
        parts.append("<+input>")
    return " && ".join(parts) or "<+input>", manual


class Builder:
    def __init__(self, j: dict):
        self.j, self.ids, self.rules = j, set(), []
        self.stages: list[dict] = []
        self.cur: list[dict] | None = None
        self.trigger: dict | None = None
        self.n = 0

    def _id(self, name: str) -> str:
        return ident(name, self.ids)

    def _ci(self) -> list[dict]:
        if self.cur is None:
            self.cur = []
            self.stages.append({"stage": {"name": "Build" if len(self.stages) == 0 else f"Build {len(self.stages) + 1}", "identifier": self._id("Build"), "type": "CI",
                                          "spec": {"cloneCodebase": True, "platform": {"os": "Linux", "arch": "Amd64"}, "runtime": {"type": "Cloud", "spec": {}}, "execution": {"steps": self.cur}}}})
        return self.cur

    def _approval(self, name: str, message: str, submitter: str) -> None:
        self.cur = None
        self.stages.append({"stage": {"name": f"Approval: {name}", "identifier": self._id("Approval " + name), "type": "Approval", "spec": {"execution": {"steps": [
            {"step": {"type": "HarnessApproval", "name": "Approve", "identifier": "approve", "timeout": "1d",
                      "spec": {"approvalMessage": message, "includePipelineExecutionHistory": True, "approvers": {"userGroups": [submitter or "<+input>"], "minimumCount": 1, "disallowPipelineExecutor": False}}}}]}}}})

    def run_step(self, s: dict, env: dict, stage_timeout: int | None, image: str | None, idx: int) -> dict:
        refs = secret_refs(s["creds"])
        envv = {**env, **refs}
        cmd = rewrite(s["cmd"])
        if s.get("dir"):
            cmd = f'cd {s["dir"]}\n{cmd}'
        label = re.sub(r"\s+", " ", cmd.split("\n")[-1].strip())[:42] or "step"
        spec: dict = {"shell": "Sh", "command": cmd}
        if image:
            spec.update({"connectorRef": "<+input>", "image": image})
        if envv:
            spec["envVariables"] = dict(envv)
        step = {"type": "Run", "name": label, "identifier": self._id(f"{idx} {label}"), "spec": spec}
        t = s.get("timeout") or stage_timeout
        if t:
            step["timeout"] = f"{t}m"
        if s.get("retry"):
            step["failureStrategies"] = [{"onFailure": {"errors": ["AllErrors"], "action": {"type": "Retry", "spec": {"retryCount": s["retry"], "retryIntervals": ["10s"], "onRetryFailure": {"action": {"type": "MarkAsFailure"}}}}}}]
        return {"step": step}

    def steps_of(self, steps: list[dict], env: dict, timeout: int | None, image: str | None, stage_name: str, notify_cond: str | None = None) -> list[dict]:
        out: list[dict] = []
        last = None
        for i, s in enumerate(steps):
            k = s["kind"]
            if k == "sh":
                last = self.run_step(s, env, timeout, image, i)
                out.append(last)
            elif k == "junit":
                if last is None:
                    last = self.run_step({"cmd": "true", "creds": [], "timeout": None, "retry": None}, env, timeout, image, i)
                    out.append(last)
                last["step"]["spec"].setdefault("reports", {"type": "JUnit", "spec": {"paths": []}})["spec"]["paths"].append(s["path"])
            elif k == "archive":
                out.append({"step": {"type": "S3Upload", "name": "Archive artifacts", "identifier": self._id("archive"), "spec": {"connectorRef": "<+input>", "region": "<+input>", "bucket": "<+input>", "sourcePath": s["path"]}}})
            elif k == "notify" and notify_cond in NOTIFY_EVENT:
                self.rules.append({"name": f"{notify_cond}-{s['via']}", "identifier": self._id("notify " + notify_cond), "events": [{"type": NOTIFY_EVENT[notify_cond]}],
                                   "notificationMethod": {"type": "Slack" if s["via"] == "slackSend" else "Email", "spec": {"webhookUrl" if s["via"] == "slackSend" else "userGroups": "<+input>" if s["via"] == "slackSend" else []}}})
            elif k in ("notify", "manual"):
                mid = s.get("id", "NOTIFY-INLINE")
                text = s.get("text", s.get("via", ""))
                out.append({"step": {"type": "Run", "name": f"MANUAL {mid}", "identifier": self._id("manual " + mid), "description": f"{MANUAL_MARK}{mid}",
                                     "spec": {"shell": "Sh", "command": f"echo 'NOT CONVERTED: {text.replace(chr(39), '')}'\nexit 1"}}})
        return out

    def group(self, name: str, steps: list[dict], extra: dict | None = None) -> dict:
        g = {"stepGroup": {"name": name, "identifier": self._id(name), "steps": steps}}
        if extra:
            g["stepGroup"].update(extra)
        return g

    def stage_group(self, st: dict, env: dict, timeout: int | None, image: str | None) -> list[dict]:
        """Returns the groups for one Jenkins stage; an input splits the run into a new CI stage."""
        senv = {**env, **{k: (f'<+secrets.getValue("{v["credentials"]}")>' if "credentials" in v else rewrite(v["value"])) for k, v in st["env"].items()}}
        tmo = st.get("timeout") or timeout
        extra = None
        if st["when"]:
            cond, manual = when_condition(st["when"])
            extra = {"when": {"stageStatus": "Success", "condition": cond}}
            if manual:
                extra["description"] = f"{MANUAL_MARK}WHEN-EXPRESSION"
        if st["input"]:
            self._approval(st["name"], st["input"]["message"], st["input"]["submitter"])
        if st["parallel"]:
            branches = [self.group(b["name"], self.steps_of(b["steps"], {**senv, **{k: (f'<+secrets.getValue("{v["credentials"]}")>' if "credentials" in v else rewrite(v["value"])) for k, v in b["env"].items()}}, b.get("timeout") or tmo, image, b["name"]),
                                   {"when": {"stageStatus": "Success", "condition": when_condition(b["when"])[0]}} if b["when"] else None) for b in st["parallel"]]
            self._ci().append(self.group(st["name"], [{"parallel": branches}], extra))
        else:
            parts, cur = [], []
            for s in st["steps"]:
                if s["kind"] == "input":
                    parts.append((cur, s))
                    cur = []
                else:
                    cur.append(s)
            first = True
            for chunk, inp in [*parts, (cur, None)]:
                ss = self.steps_of(chunk, senv, tmo, image, st["name"])
                if ss or (first and not st["input"]):
                    self._ci().append(self.group(st["name"] if first else st["name"] + " (after approval)", ss, extra))
                    first = False
                if inp:
                    self._approval(st["name"], inp["message"], inp["submitter"])
        for cond, ps in st["post"].items():
            ss = self.steps_of(ps, senv, tmo, image, st["name"], cond)
            if ss:
                self._ci().append(self.group(f"post {cond} ({st['name']})", ss, {"when": {"stageStatus": POST_STATUS.get(cond, "All")}}))
        return []


def _trigger(j: dict, ident_: str) -> str:
    trigs = []
    for t in j["triggers"]:
        if t["kind"] == "cron":
            expr = re.sub(r"\bH\b(?:\(\d+-\d+\))?", "0", t["spec"])
            trigs.append({"trigger": {"name": "cron", "identifier": "cron", "enabled": True, "pipelineIdentifier": ident_, "source": {"type": "Scheduled", "spec": {"type": "Cron", "spec": {"expression": expr}}}}})
        elif t["kind"] == "pollSCM":
            trigs.append({"trigger": {"name": "push", "identifier": "push", "enabled": True, "pipelineIdentifier": ident_, "source": {"type": "Webhook", "spec": {"type": "Github", "spec": {"type": "Push", "spec": {"connectorRef": "<+input>"}}}}}})
    return "\n---\n".join(dump(t) for t in trigs)


def convert(j: dict, name: str = "converted-pipeline", add_scans: bool = True) -> dict:
    b = Builder(j)
    pid = ident(name, set())
    penv = {k: (f'<+secrets.getValue("{v["credentials"]}")>' if "credentials" in v else rewrite(v["value"])) for k, v in j["env"].items()}
    agent = j["agent"] or {}
    image = agent.get("value") if agent.get("kind") == "docker" else None
    ptimeout = j["options"].get("timeout")
    for st in j["stages"]:
        b.stage_group(st, penv, ptimeout, image)
    for cond, ps in j["post"].items():
        ss = b.steps_of(ps, penv, ptimeout, image, "pipeline", cond)
        if ss:
            b._ci().append(b.group(f"post {cond}", ss, {"when": {"stageStatus": POST_STATUS.get(cond, "All")}}))
    scans = False
    if add_scans:
        from jenkins_migration import appsec
        if "SEC-NO-SCAN" in {f["id"] for f in appsec.scan(j)}:
            scans = True
            for s in b.stages:
                ex = s["stage"]["spec"].get("execution")
                if s["stage"]["type"] == "CI":
                    steps = ex["steps"]
                    pos = max((i + 1 for i, x in enumerate(steps) if "stepGroup" in x and re.search(r"build|compile|test|unit|package", x["stepGroup"]["name"], re.I)), default=0)
                    steps.insert(pos, b.group(SCAN_GROUP, [{"parallel": [
                        {"step": {"type": "Semgrep", "name": "SAST (Semgrep)", "identifier": "sast", "spec": {"mode": "orchestration", "config": "default", "target": {"type": "repository", "detection": "auto"}, "advanced": {"log": {"level": "info"}}}}},
                        {"step": {"type": "OsvScanner", "name": "SCA (OSV)", "identifier": "sca", "spec": {"mode": "orchestration", "config": "default", "target": {"type": "repository", "detection": "auto"}, "advanced": {"log": {"level": "info"}}}}}]}]))
                    break
    pipeline = {"name": name, "identifier": pid, "projectIdentifier": "default", "orgIdentifier": "default",
                "properties": {"ci": {"codebase": {"connectorRef": "<+input>", "repoName": "<+input>", "build": "<+input>"}}}}
    manual = [f"SHARED-LIB({n})" for n in j["libraries"]] + (["TOOL-INSTALL"] if j["tools"] else [])
    if manual:
        pipeline["description"] = MANUAL_MARK + ";".join(manual)
    if j["parameters"]:
        pipeline["variables"] = [{"name": p["name"], "type": "String", "value": f'<+input>.default({p["default"]})' if p["default"] else "<+input>"} for p in j["parameters"] if p["name"]]
    pipeline["stages"] = b.stages
    if b.rules:
        pipeline["notificationRules"] = b.rules
    trig = _trigger(j, pid)
    return {"pipeline": {"pipeline": pipeline}, "yaml": dump({"pipeline": pipeline}), "trigger_yaml": trig, "scans_added": scans}


def read_back(yaml_text: str, trigger_yaml: str = "") -> dict:
    """Reads behaviour out of the generated YAML only, never from the Jenkins model."""
    doc = yaml.safe_load(yaml_text)["pipeline"]
    atoms: dict[tuple, str] = {}
    groups_seen: dict[str, int] = {}
    ci_of: dict[str, set[int]] = {}
    manual: list[str] = [m for m in (doc.get("description", "")[len(MANUAL_MARK):].split(";") if doc.get("description", "").startswith(MANUAL_MARK) else []) if m]
    counters: dict[tuple, int] = {}

    def put(group: str, kind: str, val: str) -> None:
        k = (group, kind)
        counters[k] = counters.get(k, 0) + 1
        atoms[(group, kind, counters[k] - 1)] = val

    def walk(items: list[dict], ci: int, parent: str | None = None) -> None:
        for it in items:
            if "parallel" in it:
                names = []
                for g in it["parallel"]:
                    if "stepGroup" in g:
                        names.append(g["stepGroup"]["name"])
                    walk([g], ci, parent)
                if names:
                    put(parent or "?", "parallel", ",".join(sorted(names)))
            elif "stepGroup" in it:
                g = it["stepGroup"]
                name = re.sub(r" \(after approval\)$", "", g["name"])
                ci_of.setdefault(name, set()).add(ci)
                groups_seen[name] = groups_seen.get(name, 0) + 1
                w = g.get("when")
                if w and w.get("condition"):
                    put(name, "when", _canon_when(w))
                if w and name.startswith("post "):
                    put(name, "poststatus", w["stageStatus"])
                if (g.get("description") or "").startswith(MANUAL_MARK):
                    manual.append(g["description"][len(MANUAL_MARK):])
                walk(g["steps"], ci, name)
            elif "step" in it:
                s = it["step"]
                name = parent or "?"
                if (s.get("description") or "").startswith(MANUAL_MARK):
                    manual.append(s["description"][len(MANUAL_MARK):])
                    put(name, "cmd", "MANUAL")
                    continue
                if s["type"] == "Run":
                    sp = s["spec"]
                    put(name, "cmd", sp["command"].strip())
                    put(name, "timeout", s.get("timeout", ""))
                    fs = s.get("failureStrategies") or []
                    put(name, "retry", str(fs[0]["onFailure"]["action"]["spec"]["retryCount"]) if fs else "")
                    put(name, "secrets", ",".join(sorted(re.findall(r'getValue\("([^"]+)"\)', " ".join(map(str, (sp.get("envVariables") or {}).values()))))))
                    put(name, "image", sp.get("image", ""))
                    for p in (sp.get("reports") or {}).get("spec", {}).get("paths", []):
                        put(name, "junit", p)
                elif s["type"] == "S3Upload":
                    put(name, "archive", s["spec"]["sourcePath"])
                elif s["type"] in ("Semgrep", "OsvScanner"):
                    put(name, "scan", s["type"])

    for ci, st in enumerate(doc["stages"]):
        s = st["stage"]
        if s["type"] == "CI":
            walk(s["spec"]["execution"]["steps"], ci)
        elif s["type"] == "Approval":
            a = s["spec"]["execution"]["steps"][0]["step"]["spec"]
            put(re.sub(r"^Approval: ", "", s["name"]), "approval", a["approvalMessage"] + " | " + ",".join(a["approvers"]["userGroups"]))
    trig = []
    for d in filter(None, (yaml.safe_load(x) for x in trigger_yaml.split("\n---\n") if x.strip())):
        src = d["trigger"]["source"]
        trig.append(("cron:" + src["spec"]["spec"]["expression"]) if src["type"] == "Scheduled" else "push")
    rules = sorted(next(iter(r["events"]))["type"] + ":" + r["notificationMethod"]["type"] for r in doc.get("notificationRules", []))
    return {"atoms": atoms, "manual": manual, "triggers": trig, "notify": rules, "ci_of": {k: sorted(v) for k, v in ci_of.items()}, "variables": [v["name"] for v in doc.get("variables", [])],
            "stage_order": [re.sub(r"^Approval: ", "", st["stage"]["name"]) for st in doc["stages"] if st["stage"]["type"] == "Approval"], "group_order": list(groups_seen)}


def _canon_when(w: dict) -> str:
    c = w.get("condition", "")
    out = []
    for part in c.split(" && "):
        m = re.fullmatch(r'<\+codebase\.branch> (==|!=|=~|!~) "(.*)"', part.strip())
        if m:
            op, v = m.groups()
            v = v.replace(".*", "*")
            out.append(("!" if op in ("!=", "!~") else "") + "branch=" + v)
        else:
            out.append("expr")
    return ",".join(sorted(out))
