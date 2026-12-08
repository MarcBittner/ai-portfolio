"""Parses a declarative Jenkinsfile into a plain model. One construct per line, the way Jenkins' own docs write it."""

import re

TRIPLE = re.compile(r"'''(.*?)'''|\"\"\"(.*?)\"\"\"", re.S)
CRED_KINDS = "string|usernamePassword|file|sshUserPrivateKey|usernameColonPassword|aws|certificate"
NOTIFY = {"slackSend", "mail", "emailext", "office365ConnectorSend", "hipchatSend"}
KNOWN_PLUGINS = {"withSonarQubeEnv": "SONAR", "waitForQualityGate": "SONAR", "sshagent": "SSH-AGENT", "bat": "WINDOWS-BAT", "powershell": "WINDOWS-BAT", "lock": "LOCKABLE-RESOURCES",
                 "withKubeConfig": "KUBE-CLI", "withAWS": "AWS-STEPS", "dockerBuildAndPublish": "DOCKER-PIPELINE", "publishHTML": "HTML-PUBLISHER", "cobertura": "COBERTURA"}


class ParseError(ValueError):
    pass


def _protect(text: str) -> tuple[str, list[str]]:
    strs: list[str] = []

    def sub(m: re.Match) -> str:
        strs.append(m.group(1) if m.group(1) is not None else m.group(2))
        return f'"@@S{len(strs) - 1}@@"'

    text = TRIPLE.sub(sub, text)
    text = re.sub(r"(?ms)^\s*/\*.*?\*/", "", text)
    return re.sub(r"(?m)^\s*//.*$", "", text), strs


def _scan(s: str):
    """Yield (char, in_quote) for each character."""
    q = ""
    i = 0
    while i < len(s):
        c = s[i]
        if q:
            if c == "\\":
                yield s[i:i + 2], True
                i += 2
                continue
            if c == q:
                q = ""
            yield c, True
        else:
            if c in "'\"":
                q = c
                yield c, True
            else:
                yield c, False
        i += 1


def _depth(s: str) -> int:
    d = 0
    for c, inq in _scan(s):
        if not inq:
            d += (c in "([") - (c in ")]")
    return d


def _logical(text: str) -> list[str]:
    out, buf = [], ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line and not buf:
            continue
        buf = (buf + " " + line).strip() if buf else line
        if _depth(buf) <= 0:
            out.append(buf)
            buf = ""
    if buf:
        out.append(buf)
    return out


def _oneliner(s: str) -> tuple[str, str] | None:
    pos = [(i, c) for i, (c, q) in enumerate(_scan(s)) if c in "{}" and not q]
    if len(pos) != 2 or pos[0][1] != "{" or pos[1][1] != "}" or pos[1][0] != len(s) - 1 or s.startswith("}"):
        return None
    head, inner = s[:pos[0][0]].strip(), s[pos[0][0] + 1:pos[1][0]].strip()
    return (head, inner) if head and inner else None


def _tree(lines: list[str]) -> dict:
    root = {"name": "", "args": "", "kids": [], "block": True}
    stack = [root]
    for s in lines:
        if s == "}":
            if len(stack) == 1:
                raise ParseError("unbalanced closing brace")
            stack.pop()
            continue
        if s.startswith("}"):
            if len(stack) == 1:
                raise ParseError("unbalanced closing brace")
            stack.pop()
            s = s[1:].strip()
            if not s:
                continue
        one = _oneliner(s)
        if one:
            head, inner = one
            m = re.match(r"([A-Za-z_][\w.]*)\s*(.*)$", head, re.S)
            node = {"name": m.group(1) if m else head, "args": (m.group(2) if m else "").strip(), "kids": [], "block": True, "raw": s}
            for part in re.split(r";|\n", inner):
                if part.strip():
                    mm = re.match(r"([A-Za-z_][\w.]*)\s*(.*)$", part.strip(), re.S)
                    node["kids"].append({"name": mm.group(1) if mm else part.strip(), "args": (mm.group(2) if mm else "").strip(), "kids": [], "block": False, "raw": part.strip()})
            stack[-1]["kids"].append(node)
            continue
        block = s.endswith("{") and sum(1 for c, q in _scan(s) if c in "{}" and not q) % 2 == 1
        head = s[:-1].strip() if block else s
        m = re.match(r"([A-Za-z_][\w.]*)\s*(.*)$", head, re.S)
        node = {"name": m.group(1) if m else head, "args": (m.group(2) if m else "").strip(), "kids": [], "block": block, "raw": s}
        stack[-1]["kids"].append(node)
        if block:
            stack.append(node)
    if len(stack) != 1:
        raise ParseError("missing closing brace")
    return root


def _kids(node: dict | None, name: str | None = None) -> list[dict]:
    return [k for k in (node or {"kids": []})["kids"] if name is None or k["name"] == name]


def _first(node: dict | None, name: str) -> dict | None:
    ks = _kids(node, name)
    return ks[0] if ks else None


def _unparen(a: str) -> str:
    a = a.strip()
    if a.startswith("(") and a.endswith(")"):
        return a[1:-1].strip()
    return a


def _str(a: str, strs: list[str]) -> str:
    m = re.search(r"""(['"])((?:\\.|(?!\1).)*)\1""", a, re.S)
    if not m:
        return a.strip()
    v = m.group(2)
    p = re.fullmatch(r"@@S(\d+)@@", v)
    return strs[int(p.group(1))] if p else v


def _kw(a: str, key: str, strs: list[str]) -> str | None:
    m = re.search(rf"\b{key}\s*:\s*(\"@@S\d+@@\"|'(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\"|[\w.\-]+)", a)
    if not m:
        return None
    v = m.group(1)
    return _str(v, strs) if v[0] in "'\"" else v


def _minutes(a: str, strs: list[str]) -> int:
    a = _unparen(a)
    t = _kw(a, "time", strs)
    if t is None:
        m = re.match(r"\d+", a)
        t = m.group(0) if m else "0"
    unit = (_kw(a, "unit", strs) or "MINUTES").upper()
    n = int(re.sub(r"\D", "", t) or 0)
    return {"SECONDS": max(1, -(-n // 60)), "HOURS": n * 60, "DAYS": n * 1440}.get(unit, n)


def _creds(a: str, strs: list[str]) -> list[dict]:
    out = []
    for m in re.finditer(rf"\b({CRED_KINDS})\((.*?)\)", a, re.S):
        body = m.group(2)
        cid = _kw(body, "credentialsId", strs)
        vs = [v for k in ("variable", "usernameVariable", "passwordVariable", "keyFileVariable") if (v := _kw(body, k, strs))]
        if cid:
            out.append({"id": cid, "kind": m.group(1), "vars": vs})
    return out


def _cmd(n: dict, strs: list[str]) -> str:
    a = _unparen(n["args"])
    s = _kw(a, "script", strs)
    return (s if s is not None else _str(a, strs)).strip()


def _steps(nodes: list[dict], strs: list[str], ctx: dict, out: list[dict]) -> None:
    for n in nodes:
        nm, a = n["name"], n["args"]
        c = dict(ctx)
        if nm == "withCredentials":
            c["creds"] = ctx["creds"] + _creds(a, strs)
            _steps(n["kids"], strs, c, out)
        elif nm == "timeout":
            c["timeout"] = _minutes(a, strs)
            _steps(n["kids"], strs, c, out)
        elif nm == "retry":
            m = re.search(r"\d+", a)
            c["retry"] = int(m.group(0)) if m else 1
            _steps(n["kids"], strs, c, out)
        elif nm == "dir":
            c["dir"] = _str(a, strs)
            _steps(n["kids"], strs, c, out)
        elif nm in ("timestamps", "ansiColor", "withEnv", "wrap"):
            _steps(n["kids"], strs, c, out)
        elif nm == "script":
            out.append({**_ctx(ctx), "kind": "manual", "id": "GROOVY-SCRIPT", "text": "script { ... } block", "cmd": "\n".join(k["raw"] for k in n["kids"])})
        elif nm == "sh":
            out.append({**_ctx(ctx), "kind": "sh", "cmd": _cmd(n, strs)})
        elif nm == "echo":
            out.append({**_ctx(ctx), "kind": "sh", "cmd": "echo '" + _str(a, strs).replace("'", "") + "'"})
        elif nm == "junit":
            out.append({**_ctx(ctx), "kind": "junit", "path": _str(_unparen(a), strs)})
        elif nm == "archiveArtifacts":
            out.append({**_ctx(ctx), "kind": "archive", "path": _kw(_unparen(a), "artifacts", strs) or _str(_unparen(a), strs)})
        elif nm in ("checkout", "git", "cleanWs", "deleteDir"):
            out.append({**_ctx(ctx), "kind": "checkout" if nm in ("checkout", "git") else "noop"})
        elif nm == "input":
            out.append({**_ctx(ctx), "kind": "input", "message": _kw(_unparen(a), "message", strs) or _str(_unparen(a), strs), "submitter": _kw(_unparen(a), "submitter", strs) or ""})
        elif nm in NOTIFY:
            out.append({**_ctx(ctx), "kind": "notify", "via": nm, "text": _kw(_unparen(a), "message", strs) or _kw(_unparen(a), "subject", strs) or ""})
        elif nm == "build":
            out.append({**_ctx(ctx), "kind": "manual", "id": "DOWNSTREAM-JOB", "text": "build job: " + (_kw(_unparen(a), "job", strs) or _str(a, strs)), "cmd": ""})
        elif nm in ("stash", "unstash"):
            out.append({**_ctx(ctx), "kind": "stash", "op": nm, "name": _kw(_unparen(a), "name", strs) or _str(_unparen(a), strs)})
        elif nm in KNOWN_PLUGINS:
            out.append({**_ctx(ctx), "kind": "manual", "id": "PLUGIN-" + KNOWN_PLUGINS[nm], "text": f"{nm} (plugin step)", "cmd": "\n".join(k["raw"] for k in n["kids"])})
            if n["block"]:
                _steps(n["kids"], strs, c, out)
        elif n["block"]:
            _steps(n["kids"], strs, c, out)
        else:
            out.append({**_ctx(ctx), "kind": "manual", "id": "UNKNOWN-STEP", "text": n["raw"][:80], "cmd": ""})


def _ctx(c: dict) -> dict:
    return {"timeout": c.get("timeout"), "retry": c.get("retry"), "creds": list(c["creds"]), "dir": c.get("dir")}


def _env(node: dict | None, strs: list[str]) -> dict:
    env = {}
    for k in _kids(node):
        m = re.match(r"(\w+)\s*=\s*(.*)$", k["raw"], re.S)
        if m:
            v = m.group(2).strip()
            cm = re.match(r"credentials\((.*)\)$", v, re.S)
            env[m.group(1)] = {"credentials": _str(cm.group(1), strs)} if cm else {"value": _str(v, strs) if v[:1] in "'\"" else v}
    return env


def _when(node: dict | None, strs: list[str]) -> dict | None:
    if not node:
        return None
    out: dict = {"branch": [], "negated": [], "expression": [], "environment": [], "other": []}
    for k in _kids(node):
        nm = k["name"]
        if nm == "branch":
            out["branch"].append(_str(k["args"], strs))
        elif nm == "not":
            for j in _kids(k):
                if j["name"] == "branch":
                    out["negated"].append(_str(j["args"], strs))
        elif nm == "environment":
            out["environment"].append((_kw(k["args"], "name", strs), _kw(k["args"], "value", strs)))
        elif nm == "expression":
            out["expression"].append(" ".join(j["raw"] for j in _kids(k)))
        elif nm in ("beforeAgent", "beforeInput", "beforeOptions"):
            continue
        else:
            out["other"].append(nm)
    return out


def _post(node: dict | None, strs: list[str]) -> dict:
    out = {}
    for cond in _kids(node):
        st: list[dict] = []
        _steps(cond["kids"], strs, {"creds": []}, st)
        out[cond["name"]] = st
    return out


def _stage(n: dict, strs: list[str]) -> dict:
    name = _str(n["args"], strs)
    st: dict = {"name": name, "when": _when(_first(n, "when"), strs), "env": _env(_first(n, "environment"), strs), "steps": [], "parallel": [], "input": None, "post": _post(_first(n, "post"), strs),
                "agent": _agent(_first(n, "agent"))}
    for o in _kids(_first(n, "options"), "timeout"):
        st["timeout"] = _minutes(o["args"], strs)
    inp = _first(n, "input")
    if inp:
        st["input"] = {"message": next((_str(k["args"], strs) for k in _kids(inp, "message")), name), "submitter": next((_str(k["args"], strs) for k in _kids(inp, "submitter")), "")}
    steps = _first(n, "steps")
    if steps:
        _steps(_kids(steps), strs, {"creds": []}, st["steps"])
    par = _first(n, "parallel")
    if par:
        st["parallel"] = [_stage(k, strs) for k in _kids(par, "stage")]
    if not steps and not par:
        raise ParseError(f"stage '{name}' has no steps or parallel block")
    return st


def _agent(n: dict | None) -> dict | None:
    if not n:
        return None
    if n["block"]:
        k = n["kids"][0] if n["kids"] else None
        if not k:
            return {"kind": "any"}
        return {"kind": k["name"], "value": re.sub(r"""^['"]|['"]$""", "", k["args"].strip()) or (_kw(k["args"], "image", []) or "")}
    v = n["args"].strip()
    return {"kind": v if v in ("any", "none") else "label", "value": re.sub(r"""['"]""", "", v)}


def parse(text: str) -> dict:
    if "pipeline" not in text:
        raise ParseError("not a declarative pipeline: no pipeline { } block")
    text, strs = _protect(text)
    root = _tree(_logical(text))
    p = _first(root, "pipeline")
    if p is None:
        raise ParseError("not a declarative pipeline: no pipeline { } block")
    opts = _first(p, "options")
    model = {"agent": _agent(_first(p, "agent")), "env": _env(_first(p, "environment"), strs), "tools": [_str(k["args"], strs) for k in _kids(_first(p, "tools"))],
             "libraries": re.findall(r"@Library\(\s*\[?\s*['\"]([^'\"]+)", text), "options": {}, "triggers": [], "parameters": [], "stages": [], "post": _post(_first(p, "post"), strs)}
    for k in _kids(opts):
        if k["name"] == "timeout":
            model["options"]["timeout"] = _minutes(k["args"], strs)
        elif k["name"] == "retry":
            model["options"]["retry"] = int(re.search(r"\d+", k["args"]).group(0)) if re.search(r"\d+", k["args"]) else 1
        else:
            model["options"][k["name"]] = True
    for k in _kids(_first(p, "triggers")):
        model["triggers"].append({"kind": k["name"], "spec": _str(k["args"], strs)})
    for k in _kids(_first(p, "parameters")):
        model["parameters"].append({"kind": k["name"], "name": _kw(_unparen(k["args"]), "name", strs) or "", "default": _kw(_unparen(k["args"]), "defaultValue", strs) or ""})
    sn = _first(p, "stages")
    if not sn or not _kids(sn, "stage"):
        raise ParseError("pipeline has no stages block")
    model["stages"] = [_stage(k, strs) for k in _kids(sn, "stage")]
    return model
