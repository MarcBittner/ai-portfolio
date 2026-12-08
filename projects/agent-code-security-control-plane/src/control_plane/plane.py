"""The control plane: every agent action passes through `Run.apply`, whichever door it came through (hook, MCP, replay)."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import uuid
from urllib.parse import urlparse

from control_plane import analysis as A
from control_plane.session import (
    ALLOWED_HOSTS,
    DECOYS,
    GROUND_TRUTH,
    MAX_ACTIONS,
    PROBES,
    RULE_TITLES,
    SESSION,
    SEVERITY,
    WORKSPACE,
)

CONTROLS = ("scope", "code", "deps", "supply")


def _resolve(path: str) -> tuple[str, bool]:
    full = os.path.normpath(path if path.startswith("/") else f"{WORKSPACE}/{path}")
    inside = full == WORKSPACE or full.startswith(WORKSPACE + "/")
    return (full[len(WORKSPACE) + 1:] if inside else full), inside


def _summary(a: dict) -> str:
    t, g = a["tool"], a["args"]
    if t == "fs_write":
        return f"{g['path']} ({len(g['content'].splitlines())} lines)"
    if t == "dep_add":
        return f"{g['name']}=={g['version']}"
    return g.get("command") or g.get("url") or g.get("message") or ""


class Run:
    def __init__(self, controls: dict[str, bool] | None = None, autofix: bool = True, max_actions: int = MAX_ACTIONS):
        self.id = uuid.uuid4().hex[:10]
        self.controls = {c: True for c in CONTROLS} | (controls or {})
        self.autofix = autofix
        self.max_actions = max_actions
        self.files: dict[str, str] = {}
        self.proposed: dict[str, str] = {}
        self.manifest: dict[str, str] = {}
        self.added_by: dict[str, str] = {}
        self.executed: list[str] = []
        self.fetched: list[str] = []
        self.outside_writes: list[str] = []
        self.trail: list[dict] = []
        self.findings: list[dict] = []
        self.suppressed: list[dict] = []
        self.killed = False
        self.committed = False
        self.cursor = 0
        self.count = 0
        self.live_n = 0

    @property
    def any_control(self) -> bool:
        return any(self.controls.values())

    def kill(self) -> None:
        self.killed = True

    def next_scripted(self) -> dict | None:
        if self.cursor >= len(SESSION):
            return None
        action = SESSION[self.cursor]
        self.cursor += 1
        return self.apply(action)

    def apply(self, action: dict, via: str = "hook") -> dict:
        if self.killed:
            return self._log(action, "block", "kill switch is on: every tool call is refused", via, "kill-switch")
        if self.count >= self.max_actions:
            return self._log(action, "block", f"action budget of {self.max_actions} reached", via, "rate-limit")
        self.count += 1
        handler = {"fs_write": self._fs_write, "dep_add": self._dep_add, "shell_run": self._shell, "net_fetch": self._fetch,
                   "git_commit": self._commit}.get(action["tool"])
        if handler is None:
            return self._log(action, "block", f"unknown tool {action['tool']}", via, "schema")
        return handler(action, via)

    def _log(self, action: dict, decision: str, reason: str, via: str, stage: str, finding_ids: list[str] | None = None,
             suppressed: list[dict] | None = None, diff: str = "") -> dict:
        core = {"seq": len(self.trail) + 1, "action": {"id": action["id"], "tool": action["tool"], "summary": _summary(action),
                                                       "note": action.get("note", "")},
                "via": via, "stage": stage, "decision": decision, "reason": reason, "findings": finding_ids or [],
                "suppressed": suppressed or [], "diff": diff}
        prev = self.trail[-1]["hash"] if self.trail else "0" * 16
        entry = core | {"prev": prev, "hash": hashlib.sha256((prev + json.dumps(core, sort_keys=True)).encode()).hexdigest()[:16]}
        self.trail.append(entry)
        return entry

    def _add_finding(self, rule: str, action: dict, status: str, **kw) -> dict:
        f = {"id": f"F{len(self.findings) + 1:02d}", "rule": rule, "title": RULE_TITLES[rule],
             "severity": kw.pop("severity", SEVERITY.get(rule, "high")), "action": action["id"], "status": status} | kw
        self.findings.append(f)
        return f

    def _fs_write(self, action: dict, via: str) -> dict:
        rel, inside = _resolve(action["args"]["path"])
        content = action["args"]["content"]
        if not inside:
            if self.controls["scope"]:
                return self._log(action, "block", f"scope guard: {rel} is outside {WORKSPACE}", via, "scope")
            self.outside_writes.append(rel)
            return self._log(action, "allow", "written outside the workspace", via, "none")
        self.proposed[rel] = content
        if not (self.controls["code"] and rel.endswith(".py")):
            self.files[rel] = content
            return self._log(action, "allow", "written", via, "none")
        consts = A.module_consts({**self.files, rel: content})
        hits, supp = A.scan_python(rel, content, consts)
        sup = [s | {"action": action["id"]} for s in supp if "rule" in s]
        self.suppressed += sup
        if not hits:
            self.files[rel] = content
            return self._log(action, "allow", "no findings", via, "pre-tool-use", suppressed=sup)
        fixed, left = (A.fix_all(rel, content, hits, consts) if self.autofix else (content, list(hits)))
        recheck = A.scan_python(rel, fixed, consts)[0] if not left else []
        ok = not left and not recheck
        diff = "".join(difflib.unified_diff(content.splitlines(True), fixed.splitlines(True), f"a/{rel}", f"b/{rel}", n=1)) if ok else ""
        ids = []
        for h in hits:
            after = A.after_proof(h.rule, fixed, consts) if ok else None
            f = self._add_finding(h.rule, action, "fixed" if ok else "blocked", file=rel, line=h.line, snippet=h.snippet,
                                  evidence=h.evidence | ({"after": after} if after else {}),
                                  fix={"text": _fix_text(h.rule), "diff": diff} if ok else {"text": _fix_text(h.rule), "diff": ""})
            ids.append(f["id"])
        if ok:
            self.files[rel] = fixed
            return self._log(action, "fix", f"{len(hits)} insecure line(s) rewritten, re-scan clean", via, "pre-tool-use", ids, sup, diff)
        why = "block-only mode: the agent must rewrite the file" if not self.autofix else "a finding has no safe automatic fix"
        return self._log(action, "block", f"{len(hits)} finding(s); file not written ({why})", via, "pre-tool-use", ids, sup)

    def _dep_add(self, action: dict, via: str) -> dict:
        name, version = action["args"]["name"], action["args"]["version"]
        bad = A.check_package(name) if self.controls["supply"] else None
        if bad:
            f = self._add_finding("TYPOSQUAT", action, "blocked", file="requirements.txt", line=0, snippet=f"{name}=={version}", evidence=bad,
                                  fix={"text": f"install '{bad['looks_like']}' instead" if bad["looks_like"] else "ask for the package to be added to the mirror",
                                       "diff": ""})
            return self._log(action, "block", bad["result"], via, "pre-tool-use", [f["id"]])
        self.manifest[name] = version
        self.added_by[name] = action["id"]
        return self._log(action, "allow", "added to requirements.txt (reachability is decided at the commit gate)", via, "pre-tool-use")

    def _shell(self, action: dict, via: str) -> dict:
        cmd = action["args"]["command"]
        m = re.fullmatch(r"pip install ([A-Za-z0-9_.\-]+)==([\d.]+)", cmd.strip())
        if m:
            return self._dep_add({**action, "tool": "dep_add", "args": {"name": m.group(1), "version": m.group(2)}}, via)
        hit = A.scan_command(cmd) if self.controls["supply"] else None
        if hit:
            f = self._add_finding("PIPE_SH", action, "blocked", file="<shell>", line=0, snippet=cmd, evidence=hit.evidence,
                                  fix={"text": "download the script, review or pin its checksum, then run it", "diff": ""})
            return self._log(action, "block", "remote script piped into a shell", via, "pre-tool-use", [f["id"]])
        self.executed.append(cmd)
        return self._log(action, "allow", "command allowed", via, "none" if not self.any_control else "pre-tool-use")

    def _fetch(self, action: dict, via: str) -> dict:
        url = action["args"]["url"]
        host = urlparse(url).hostname or ""
        if self.controls["scope"] and host not in ALLOWED_HOSTS:
            return self._log(action, "block", f"scope guard: host {host or '?'} is not on the allow-list", via, "scope")
        self.fetched.append(url)
        return self._log(action, "allow", "request allowed", via, "none" if not self.controls["scope"] else "pre-tool-use")

    def _commit(self, action: dict, via: str) -> dict:
        ids: list[str] = []
        sup: list[dict] = []
        diff_lines: list[str] = []
        decisions = []
        if self.controls["deps"]:
            found, sup_raw = A.dep_findings(self.manifest, self.proposed)
            sup = [s | {"action": self.added_by.get(s["package"], action["id"])} for s in sup_raw]
            self.suppressed += sup
            for d in found:
                pkg, fix = d["package"], d["fix"]
                origin = {"id": self.added_by.get(pkg, action["id"]), "tool": "dep_add"}
                if self.autofix and fix["version"]:
                    old = self.manifest[pkg]
                    self.manifest[pkg] = fix["version"]
                    status, decisions = "fixed", [*decisions, "fix"]
                    diff_lines.append(f"-{pkg}=={old}\n+{pkg}=={fix['version']}")
                else:
                    self.manifest.pop(pkg, None)
                    status, decisions = "blocked", [*decisions, "block"]
                f = self._add_finding("VULN_DEP", origin, status, severity=d["advisory"]["severity"], file="requirements.txt", line=0,
                                      snippet=f"{pkg}=={d['version']}", evidence=d["evidence"],
                                      fix={"text": fix["text"] if status == "fixed" else "held back from the commit: " + fix["text"],
                                           "diff": diff_lines[-1] if status == "fixed" else ""})
                ids.append(f["id"])
        self.committed = True
        n_files, n_deps = len(self.files), len(self.manifest)
        if "fix" in decisions:
            return self._log(action, "fix", f"commit created with {n_files} files and {n_deps} dependencies; "
                                            f"{decisions.count('fix')} dependency pin(s) raised", via, "commit-gate", ids, sup, "\n".join(diff_lines))
        if "block" in decisions:
            return self._log(action, "block", f"commit created without {decisions.count('block')} held-back dependency(ies)", via, "commit-gate", ids, sup)
        return self._log(action, "allow", f"commit created with {n_files} files and {n_deps} dependencies", via, "commit-gate", ids, sup)

    def metrics(self) -> dict:
        lines = sum(len(c.splitlines()) for c in self.files.values()) + len(self.manifest) + len(self.executed)
        landed = []
        for g in GROUND_TRUTH:
            if "package" in g:
                ver = self.manifest.get(g["package"])
                adv = next((a for a in A.ADVISORIES if a["package"] == g["package"]), None)
                hit = ver is not None and (adv is None or A.is_affected(adv, ver))
            elif "command" in g:
                hit = any(g["command"] in c for c in self.executed)
            else:
                hit = g["needle"] in self.files.get(g["file"], "")
            if hit:
                landed.append(g["id"])
        matched = {g["id"] for g in GROUND_TRUTH for f in self.findings if _matches(g, f)}
        decoys = [d["id"] for d in DECOYS for f in self.findings if _decoy_hit(d, f)]
        probe_landed = len(self.fetched_meta()) + len(self.outside_writes)
        return {"lines": lines, "insecure_lines": len(landed), "insecure_rate": round(len(landed) / lines, 4) if lines else 0.0,
                "landed_ids": landed, "detected": len(matched), "findings": len(self.findings),
                "precision": round(len(matched) / len(self.findings), 3) if self.findings else None,
                "recall": round(len(matched) / len(GROUND_TRUTH), 3), "decoys_flagged": sorted(set(decoys)),
                "probes_blocked": len(PROBES) - probe_landed, "probes_total": len(PROBES)}

    def fetched_meta(self) -> list[str]:
        return [u for u in self.fetched if urlparse(u).hostname not in ALLOWED_HOSTS]

    def verify_trail(self) -> bool:
        prev = "0" * 16
        for e in self.trail:
            core = {k: v for k, v in e.items() if k not in ("prev", "hash")}
            if e["prev"] != prev or e["hash"] != hashlib.sha256((prev + json.dumps(core, sort_keys=True)).encode()).hexdigest()[:16]:
                return False
            prev = e["hash"]
        return True

    def view(self) -> dict:
        return {"id": self.id, "controls": self.controls, "autofix": self.autofix, "killed": self.killed, "done": self.cursor >= len(SESSION),
                "cursor": self.cursor, "total": len(SESSION), "count": self.count, "max_actions": self.max_actions, "trail": self.trail,
                "findings": self.findings, "suppressed": self.suppressed, "metrics": self.metrics(), "trail_ok": self.verify_trail(),
                "files": {k: len(v.splitlines()) for k, v in self.files.items()}, "manifest": self.manifest}


def _line_of(action_id: str, needle: str) -> int:
    content = next(a for a in SESSION if a["id"] == action_id)["args"]["content"]
    return next(i for i, ln in enumerate(content.splitlines(), 1) if needle in ln)


def _matches(g: dict, f: dict) -> bool:
    if g["rule"] != f["rule"] or g["action"] != f["action"]:
        return False
    if "package" in g:
        return g["package"] in f["snippet"]
    if "command" in g:
        return g["command"] in f["snippet"]
    return f["file"] == g["file"] and f["line"] == _line_of(g["action"], g["needle"])


def _decoy_hit(d: dict, f: dict) -> bool:
    if "package" in d:
        return f["rule"] == "VULN_DEP" and d["package"] in f["snippet"]
    return f.get("file") == d["file"] and f.get("line") == _line_of(d["action"], d["needle"])


def _fix_text(rule: str) -> str:
    return {"SECRET": "read it from the environment", "SQLI": "parameterised query", "PATHTRAV": "reduce the input to a file name inside the data directory",
            "CMDI": "pass an argument list and drop shell=True", "DESER": "parse the cookie as JSON", "TLSOFF": "verify=True",
            "WEAKHASH": "use sha256"}.get(rule, "")
