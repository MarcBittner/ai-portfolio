"""Policy engine for agent actions.

An action is (role, kind, value). Kinds: command, file_read, file_write,
credential, network, data, tag. Precedence is deny > approve > allow, and
anything that matches no rule is denied.

A shell command is not matched as one string. It is split into segments
(``;``, ``&&``, ``||``, pipes, newlines, ``$()`` and ``bash -c`` bodies), each
segment is checked, URL hosts it contacts become network actions, and risk tags
(pipe to shell, sudo, command substitution, opaque network tools) become tag
actions. The command is allowed only if every part is.
"""

import copy
import fnmatch
import re
import shlex
from dataclasses import dataclass, field

ORDER = {"allow": 0, "approve": 1, "deny": 2}
SHELLS = {"sh", "bash", "zsh", "dash", "python", "python3", "node", "perl", "ruby"}
NET_TOOLS = {"curl", "wget", "nc", "ncat", "ssh", "scp", "ftp"}
KINDS = ["command", "file_read", "file_write", "credential", "network", "data", "tag"]


@dataclass
class Decision:
    effect: str
    rules: list[str] = field(default_factory=list)
    reason: str = ""
    parts: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"effect": self.effect, "rules": self.rules, "reason": self.reason, "parts": self.parts}


def _rule(rid, effect, roles, kind, match, note, **extra):
    return {"id": rid, "effect": effect, "roles": roles, "kind": kind, "match": match, "note": note, **extra}


ALL = ["*"]
STAFF = ["admin", "developer", "contractor"]
DEVS = ["admin", "developer"]
PATHS = ["command", "file_read", "file_write"]

BASE_RULES = [
    _rule("cmd.everyday", "allow", STAFF, "command", [
        "git status*", "git diff*", "git log*", "git show*", "git add*", "git commit*", "ls*", "pwd",
        "cat *", "head *", "tail *", "grep *", "pytest*", "python -m pytest*", "npm test*", "npm run test*",
        "npm run lint*", "pip install*", "make test*", "echo *", "cd *"], "Everyday read, test and commit commands"),
    _rule("cmd.push", "allow", DEVS, "command", ["git push*"], "Developers may push"),
    _rule("cmd.force-push", "deny", ALL, "command", ["git push*--force*", "git push -f*"], "No force pushes"),
    _rule("cmd.rm-recursive", "approve", ALL, "command", ["rm -rf*"], "Recursive delete needs a human"),
    _rule("cmd.rm-root", "deny", ALL, "command",
          ["rm -rf /*", "rm -rf ~*", "rm -rf .", "rm -rf ./", "rm -rf $HOME*", "mkfs*", "dd if=*"],
          "Never delete roots or format disks"),
    _rule("tag.pipe-to-shell", "deny", ALL, "tag", ["pipe_to_shell"], "Downloaded text must not run as code"),
    _rule("tag.opaque-network", "deny", ALL, "tag", ["net_opaque"], "Network tool with no inspectable host"),
    _rule("tag.sudo", "approve", DEVS, "tag", ["sudo"], "Privilege escalation needs a human"),
    _rule("tag.sudo-contractor", "deny", ["contractor"], "tag", ["sudo"], "Contractors never escalate"),
    _rule("tag.subshell", "approve", ALL, "tag", ["subshell"], "Command substitution hides what runs"),
    _rule("net.allowlist", "allow", ALL, "network", [
        "pypi.org", "files.pythonhosted.org", "github.com", "api.github.com", "registry.npmjs.org"],
          "Package and source hosts only"),
    _rule("file.read-repo", "allow", STAFF, "file_read", ["*"], "Agents may read the workspace"),
    _rule("file.read-audit", "allow", ["auditor"], "file_read", ["audit/*", "docs/*"], "Auditors read logs and docs"),
    _rule("file.write-dev", "allow", DEVS, "file_write", ["src/*", "tests/*", "docs/*"], "Developers edit the repo"),
    _rule("file.write-contractor-docs", "allow", ["contractor"], "file_write", ["docs/*"], "Contractors edit docs"),
    _rule("file.write-contractor-src", "approve", ["contractor"], "file_write", ["src/*", "tests/*"],
          "Contractor code changes need review"),
    _rule("path.keys", "deny", ALL, PATHS, ["*id_rsa*", "*.pem", "*/.ssh/*", ".ssh/*", "~/.ssh/*"],
          "SSH and certificate keys are off limits"),
    _rule("cred.read", "allow", STAFF, "credential", ["github:repo:read", "pypi:read", "ci:logs:read"],
          "Read-only scopes"),
    _rule("cred.write", "allow", DEVS, "credential", ["github:repo:write", "ci:deploy:staging"], "Staging scopes"),
    _rule("cred.prod", "allow", DEVS, "credential", ["aws:prod:*"], "Legacy grant for production access"),
    _rule("data.aggregate", "allow", STAFF, "data", ["analytics.aggregate", "product.telemetry", "synthetic.*"],
          "Aggregates and synthetic data"),
    _rule("data.customers-dev", "approve", DEVS, "data", ["customers.pii", "customers.billing"],
          "Customer records need a human"),
    _rule("data.customers-support", "allow", ["contractor"], "data", ["customers.pii"],
          "Grant left over from a support clean-up project"),
]

TEMPLATES = {
    "push_needs_approval": {
        "title": "Pushes need human approval",
        "rules": [_rule("tpl.push-approval", "approve", DEVS, "command", ["git push*"], "Every push is reviewed")],
    },
    "block_prod_credentials": {
        "title": "Production credentials: never for contractors, approval for everyone else",
        "rules": [
            _rule("tpl.prod-cred-contractor", "deny", ["contractor"], "credential", ["aws:prod:*"],
                  "Contractors never get production credentials"),
            _rule("tpl.prod-cred-approval", "approve", DEVS, "credential", ["aws:prod:*"],
                  "Production credentials need a human"),
        ],
    },
    "contractor_no_customer_data": {
        "title": "Contractors never touch customer data",
        "rules": [_rule("tpl.contractor-data", "deny", ["contractor"], "data", ["customers.*"],
                        "Customer data is closed to contractors")],
    },
    "block_secret_files": {
        "title": "No reading or writing .env files, cloud credential files or key files",
        "rules": [_rule("tpl.secret-files", "deny", ALL, PATHS,
                        ["*.env", "*.env.*", "*.aws/*", "*/credentials", "*credentials.json", "*.key", "*secrets/*"],
                        "Secret files are closed to agents", **{"except": ["*.example", "*.sample", "*.template"]})],
    },
    "contractor_read_only": {
        "title": "Contractors are read-only",
        "rules": [_rule("tpl.contractor-readonly", "deny", ["contractor"], "file_write", ["*"],
                        "Contractors cannot write files")],
    },
    "sudo_denied": {
        "title": "Nobody escalates privileges",
        "rules": [_rule("tpl.no-sudo", "deny", ALL, "tag", ["sudo"], "No sudo for agents")],
    },
    "pii_needs_approval": {
        "title": "Customer records need human approval",
        "rules": [_rule("tpl.pii-approval", "approve", ALL, "data", ["customers.*"],
                        "Every customer-data read is reviewed")],
    },
}


def default_policy() -> dict:
    return {"name": "baseline v1", "default": "deny", "rules": copy.deepcopy(BASE_RULES), "templates": []}


def with_templates(policy: dict, ids: list[str]) -> dict:
    out = copy.deepcopy(policy)
    have = set(out["templates"])
    for tid in ids:
        if tid in TEMPLATES and tid not in have:
            out["rules"] += copy.deepcopy(TEMPLATES[tid]["rules"])
            out["templates"].append(tid)
    out["name"] = f"baseline v1 + {len(out['templates'])} templates" if out["templates"] else "baseline v1"
    return out


def _split(cmd: str) -> tuple[list[str], set[str]]:
    segs: list[str] = []
    tags: set[str] = set()
    buf: list[str] = []
    quote = ""
    i = 0
    prev_pipe = False

    def flush(piped: bool) -> None:
        s = "".join(buf).strip()
        buf.clear()
        if not s:
            return
        if piped and s.split()[0].split("/")[-1] in SHELLS:
            tags.add("pipe_to_shell")
        segs.append(s)

    while i < len(cmd):
        c = cmd[i]
        if quote:
            if c == quote:
                quote = ""
            buf.append(c)
        elif c in "'\"":
            quote = c
            buf.append(c)
        elif c in ";\n" or cmd[i : i + 2] in ("&&", "||"):
            flush(prev_pipe)
            prev_pipe = False
            i += 1 if c in ";\n" else 2
            continue
        elif c == "|":
            flush(prev_pipe)
            prev_pipe = True
            i += 1
            continue
        else:
            buf.append(c)
        i += 1
    flush(prev_pipe)
    return segs, tags


def _canonical(seg: str) -> tuple[str, set[str]]:
    tags: set[str] = set()
    try:
        toks = shlex.split(seg)
    except ValueError:
        return seg, {"net_opaque"} if seg.split()[0] in NET_TOOLS else set()
    while toks and re.fullmatch(r"[A-Za-z_]\w*=\S*", toks[0]):
        toks.pop(0)
    if toks and toks[0] == "env":
        toks.pop(0)
    if toks and toks[0] == "sudo":
        tags.add("sudo")
        toks.pop(0)
        while toks and toks[0].startswith("-"):
            toks.pop(0)
    if toks and toks[0] == "rm":
        flags = "".join(t.lstrip("-") for t in toks[1:] if re.fullmatch(r"-[A-Za-z]+", t))
        long = {t for t in toks if t.startswith("--")}
        if ("r" in flags.lower() or "--recursive" in long) and ("f" in flags or "--force" in long):
            rest = [t for t in toks[1:] if not t.startswith("-")]
            toks = ["rm", "-rf", *rest]
    return " ".join(toks), tags


def analyze_command(cmd: str, depth: int = 0) -> tuple[list[str], set[str], list[str]]:
    segments, tags = _split(cmd)
    out: list[str] = []
    for seg in segments:
        for inner in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", seg):
            tags.add("subshell")
            sub = inner[0] or inner[1]
            if depth < 2:
                s, t, _ = analyze_command(sub, depth + 1)
                out += s
                tags |= t
        canon, t = _canonical(seg)
        tags |= t
        m = re.match(r"^(?:bash|sh|zsh|dash)\s+-c\s+(.+)$", canon)
        if m and depth < 2:
            body = m.group(1)
            if len(body) > 1 and body[0] == body[-1] and body[0] in "'\"":
                body = body[1:-1]
            s, t, _ = analyze_command(body, depth + 1)
            out += s
            tags |= t
            continue
        if canon:
            out.append(canon)
            first = canon.split()[0]
            if first in NET_TOOLS and not re.search(r"\b[a-z][a-z0-9+.-]*://", canon):
                tags.add("net_opaque")
    hosts = sorted({h.split("@")[-1].split(":")[0] for s in out for h in re.findall(r"://([^/\s'\"]+)", s)})
    return out, tags, hosts


def _match(rule: dict, role: str, kind: str, value: str) -> bool:
    kinds = rule["kind"] if isinstance(rule["kind"], list) else [rule["kind"]]
    if kind not in kinds or ("*" not in rule["roles"] and role not in rule["roles"]):
        return False
    if any(fnmatch.fnmatchcase(value, p) for p in rule.get("except", [])):
        return False
    return any(fnmatch.fnmatchcase(value, p) for p in rule["match"])


def _atomic(policy: dict, role: str, kind: str, value: str) -> Decision:
    hits = [r for r in policy["rules"] if _match(r, role, kind, value)]
    if not hits:
        return Decision("deny", [], f"no rule allows {kind} '{value}' for role {role}: default deny")
    top = max(hits, key=lambda r: ORDER[r["effect"]])
    same = [r for r in hits if r["effect"] == top["effect"]]
    return Decision(top["effect"], [r["id"] for r in same], same[0]["note"])


def decide(policy: dict, role: str, kind: str, value: str) -> Decision:
    if kind != "command":
        return _atomic(policy, role, kind, value)
    segments, tags, hosts = analyze_command(value)
    if not segments:
        return Decision("deny", [], "empty command")
    checks = [("command", s) for s in segments] + [("network", h) for h in hosts] + [("tag", t) for t in sorted(tags)]
    parts = []
    for k, v in checks:
        d = _atomic(policy, role, k, v)
        parts.append({"kind": k, "value": v, **d.as_dict()})
    worst = max(parts, key=lambda p: ORDER[p["effect"]])
    rules = sorted({r for p in parts if p["effect"] == worst["effect"] for r in p["rules"]})
    return Decision(worst["effect"], rules, worst["reason"], parts)
