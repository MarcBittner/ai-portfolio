"""Intake: facts read from call notes and from the repository, each with the place it came from."""
from __future__ import annotations

import re
import shlex
from typing import Any

SECRET_NAME = re.compile(r"(URL|KEY|TOKEN|SECRET|PASSWORD|DSN)$")
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4}
REGION = re.compile(r"\b((?:us|eu|ap)-(?:east|west|central|south)[a-z]*-\d)\b")


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def _line_of(text: str, pattern: str) -> int:
    for i, line in enumerate(text.splitlines(), 1):
        if re.search(pattern, line):
            return i
    return 1


def note_facts(notes: list[dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}

    def put(key: str, value: Any, note: dict, quote: str) -> None:
        out.setdefault(key, {"value": value, "source": note["id"], "quote": quote})

    for n in notes:
        for s in sentences(n["text"]):
            low = s.lower()
            m = REGION.search(s)
            if m and re.search(r"must|only|stay|run", low):
                put("region", m.group(1), n, s)
            m = re.search(r"(?:fewer than|at least|never run fewer than|keep at least)\s+(two|three|four|\d)", low)
            if m:
                w = m.group(1)
                put("min_tasks", NUMBER_WORDS.get(w) or int(w), n, s)
            m = re.search(r"\b(CC-\d+)\b", s)
            if m:
                put("cost_center", m.group(1), n, s)
            if re.search(r"approv|sign-off|sign off", low):
                put("approval", True, n, s)
            m = re.search(r"health check (?:calls|hits|probes) (/[\w-]+)", s)
            if m:
                put("customer_health_path", m.group(1), n, s)
                t = re.search(r"target group (tg-[\w-]+)", s)
                if t:
                    put("customer_target_group", t.group(1), n, s)
            if re.search(r"private npm registry|never end up in an image layer", low):
                put("no_token_in_layer", True, n, s)
    return out


def repo_facts(repo: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {"routes": [], "secret_envs": [], "plain_envs": []}
    if "requirements.txt" in repo:
        out["stack"] = "python"
        proc = repo.get("Procfile", "")
        m = re.search(r"^web:\s*(.+)$", proc, re.M)
        if m:
            out["cmd"] = shlex.split(m.group(1))
            pm = re.search(r"--port\s+(\d+)", m.group(1))
            if pm:
                out["port"] = {"value": int(pm.group(1)), "file": "Procfile", "line": _line_of(proc, "--port")}
        for path, text in repo.items():
            if not path.endswith(".py"):
                continue
            for i, line in enumerate(text.splitlines(), 1):
                r = re.search(r'@app\.(?:get|post)\(\s*["\'](/[^"\']*)["\']', line)
                if r:
                    out["routes"].append({"path": r.group(1), "file": path, "line": i})
                for e in re.findall(r'os\.environ(?:\.get)?[\[(]\s*["\'](\w+)["\']', line):
                    _env(out, e, path, i)
    elif "package.json" in repo:
        out["stack"] = "node"
        out["cmd"] = ["node", "server.js"]
        for path, text in repo.items():
            if not path.endswith(".js"):
                continue
            for i, line in enumerate(text.splitlines(), 1):
                r = re.search(r'app\.(?:get|post)\(\s*["\'](/[^"\']*)["\']', line)
                if r:
                    out["routes"].append({"path": r.group(1), "file": path, "line": i})
                for e in re.findall(r"process\.env\.(\w+)", line):
                    if e != "PORT":
                        _env(out, e, path, i)
                lm = re.search(r"listen\(\s*(?:process\.env\.PORT\s*\|\|\s*)?(\d+)", line)
                if lm:
                    out["port"] = {"value": int(lm.group(1)), "file": path, "line": i}
        npmrc = repo.get(".npmrc", "")
        rm = re.search(r"^(@[\w-]+):registry=https://([\w.-]+)/", npmrc, re.M)
        if rm:
            out["private_registry"] = {"scope": rm.group(1), "host": rm.group(2), "file": ".npmrc",
                                       "line": _line_of(npmrc, "registry=")}
    health = next((r for r in out["routes"] if "health" in r["path"]), None)
    out["health"] = health
    return out


def _env(out: dict, name: str, path: str, line: int) -> None:
    kind = "secret_envs" if SECRET_NAME.search(name) else "plain_envs"
    if not any(e["name"] == name for e in out[kind]):
        out[kind].append({"name": name, "file": path, "line": line})


def extract(customer: dict, repo: dict[str, str]) -> dict[str, Any]:
    nf = note_facts(customer["notes"])
    rf = repo_facts(repo)
    return {
        "id": customer["id"], "name": customer["name"], "slug": customer["slug"], "notes": nf, "repo": rf,
        "region": nf.get("region", {}).get("value", "us-east-1"),
        "min_tasks": nf.get("min_tasks", {}).get("value", 1),
        "cost_center": nf.get("cost_center", {}).get("value", ""),
        "approval_required": bool(nf.get("approval")),
        "port": rf.get("port", {}).get("value", 0),
        "health_path": rf["health"]["path"] if rf["health"] else "",
    }
