from __future__ import annotations

import json
import re

from rollout_kit.data import PKGS, REPOS, SEV, TRANSITIVE

COPYLEFT = ("GPL", "AGPL", "LGPL", "MPL")

FIELDS = {
    "typosquat": "bool", "install_script": "bool", "net_at_install": "bool",
    "maint_changed_days": "num", "max_cve_rank": "num", "cve_reachable": "bool",
    "copyleft": "bool", "deprecated": "bool", "downloads": "num", "is_dev": "bool",
    "is_transitive": "bool", "repo_distributed": "bool",
}
OPS = {"==", "!=", ">=", "<=", ">", "<"}

DEFAULT_RULES = [
    {"id": "typosquat", "when": [{"field": "typosquat", "op": "==", "value": True}], "action": "block"},
    {"id": "install_net", "when": [{"field": "install_script", "op": "==", "value": True},
                                   {"field": "net_at_install", "op": "==", "value": True}],
     "action": "block"},
    {"id": "critical_cve", "when": [{"field": "max_cve_rank", "op": ">=", "value": 4}], "action": "block"},
    {"id": "high_cve", "when": [{"field": "max_cve_rank", "op": "==", "value": 3}], "action": "warn"},
    {"id": "medium_cve", "when": [{"field": "max_cve_rank", "op": "==", "value": 2}], "action": "warn"},
    {"id": "fresh_maintainer", "when": [{"field": "maint_changed_days", "op": "<", "value": 30}],
     "action": "warn"},
    {"id": "copyleft", "when": [{"field": "copyleft", "op": "==", "value": True}], "action": "warn"},
    {"id": "deprecated", "when": [{"field": "deprecated", "op": "==", "value": True}], "action": "warn"},
    {"id": "install_script", "when": [{"field": "install_script", "op": "==", "value": True}],
     "action": "warn"},
]

REASON = {
    "typosquat": "its name imitates another package",
    "install_net": "it runs an install script that reaches the network",
    "critical_cve": "it has a critical advisory",
    "high_cve": "it has a high-severity advisory",
    "medium_cve": "it has a medium-severity advisory",
    "fresh_maintainer": "its maintainer changed recently",
    "copyleft": "it carries a copyleft license",
    "deprecated": "it is deprecated",
    "install_script": "it runs an install script",
}


class ManifestError(ValueError):
    pass


def parse_manifest(text: str, eco: str) -> list[tuple[str, str, bool]]:
    """Returns (name, version, is_dev). Dev is marked by '# dev' in requirements or devDependencies."""
    out: list[tuple[str, str, bool]] = []
    if eco == "npm":
        try:
            doc = json.loads(text)
        except json.JSONDecodeError as e:
            raise ManifestError(f"package.json is not valid JSON: {e.msg}") from e
        for key, dev in (("dependencies", False), ("devDependencies", True)):
            for name, spec in (doc.get(key) or {}).items():
                out.append((name, re.sub(r"^[~^>=<\s]+", "", str(spec)), dev))
    else:
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith(("#", "-")):
                continue
            dev = bool(re.search(r"#\s*dev\b", line))
            line = line.split("#")[0].strip()
            m = re.match(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?\s*(?:==|>=|~=)\s*([\w.]+)", line)
            if not m:
                m2 = re.match(r"^([A-Za-z0-9_.\-]+)\s*$", line)
                if not m2:
                    raise ManifestError(f"cannot read requirement line: {raw.strip()[:60]!r}")
                out.append((m2.group(1).lower(), "", dev))
                continue
            out.append((m.group(1).lower(), m.group(2), dev))
    if not out:
        raise ManifestError("no dependencies found")
    return out


def guess_eco(text: str) -> str:
    return "npm" if text.lstrip().startswith("{") else "pypi"


def resolve(entries, eco: str) -> list[dict]:
    rows, seen = [], set()
    for name, ver, dev in entries:
        for n, v, tr in [(name, ver, False)] + [(t, "", True) for t in TRANSITIVE.get(f"{eco}:{name}", [])]:
            if (n, tr) in seen:
                continue
            seen.add((n, tr))
            rows.append({"name": n, "requested": v, "dev": dev, "transitive": tr,
                         "via": name if tr else "", "pkg": PKGS.get(f"{eco}:{n}")})
    return rows


def features(row: dict, repo_distributed: bool) -> dict:
    p = row["pkg"]
    return {
        "typosquat": bool(p["typosquat_of"]), "install_script": p["install_script"],
        "net_at_install": p["net_at_install"], "maint_changed_days": p["maint_changed_days"],
        "max_cve_rank": max([SEV[c["sev"]] for c in p["cves"]], default=0),
        "cve_reachable": any(c["reachable"] for c in p["cves"]),
        "copyleft": p["license"].startswith(COPYLEFT), "deprecated": p["deprecated"],
        "downloads": p["downloads"], "is_dev": row["dev"], "is_transitive": row["transitive"],
        "repo_distributed": repo_distributed,
    }


def validate_rule(rule: dict) -> dict:
    """Raises ValueError with a reason; returns a normalised rule."""
    if not isinstance(rule, dict):
        raise ValueError("rule must be an object")
    rid = str(rule.get("id", "")).strip()
    if not re.fullmatch(r"[a-z][a-z0-9_]{2,30}", rid):
        raise ValueError("id must be 3-31 chars: lowercase letters, digits, underscore")
    if rule.get("action") not in ("block", "warn"):
        raise ValueError("action must be block or warn")
    conds = rule.get("when")
    if not isinstance(conds, list) or not 1 <= len(conds) <= 5:
        raise ValueError("when needs 1 to 5 conditions")
    clean = []
    for c in conds:
        f, op, val = c.get("field"), c.get("op"), c.get("value")
        if f not in FIELDS:
            raise ValueError(f"unknown field {f!r}; allowed: {', '.join(sorted(FIELDS))}")
        if op not in OPS:
            raise ValueError(f"unknown operator {op!r}")
        if FIELDS[f] == "bool":
            if not isinstance(val, bool) or op not in ("==", "!="):
                raise ValueError(f"{f} takes true/false with == or !=")
        elif isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"{f} takes a number")
        clean.append({"field": f, "op": op, "value": val})
    return {"id": rid, "when": clean, "action": rule["action"], "custom": True}


_CMP = {"==": lambda a, b: a == b, "!=": lambda a, b: a != b, ">=": lambda a, b: a >= b,
        "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b}


def matches(rule: dict, feats: dict) -> bool:
    return all(_CMP[c["op"]](feats[c["field"]], c["value"]) for c in rule["when"])


def scan_repo(repo: str, manifest: str, eco: str, rules: list[dict], distributed: bool = False) -> dict:
    rows, unknown = [], []
    for r in resolve(parse_manifest(manifest, eco), eco):
        if r["pkg"] is None:
            unknown.append(r["name"])
            continue
        f = features(r, distributed)
        hits = [x["id"] for x in rules if matches(x, f)]
        acts = [x["action"] for x in rules if x["id"] in hits]
        verdict = "block" if "block" in acts else "warn" if acts else "ok"
        p = r["pkg"]
        rows.append({"repo": repo, "name": r["name"], "version": p["ver"], "dev": r["dev"],
                     "transitive": r["transitive"], "via": r["via"], "verdict": verdict,
                     "hits": hits, "facts": facts(p, f)})
    return {"repo": repo, "eco": eco, "rows": rows, "unknown": unknown}


def facts(p: dict, f: dict) -> dict:
    return {"license": p["license"], "downloads": p["downloads"], "install_script": p["install_script"],
            "net_at_install": p["net_at_install"], "typosquat_of": p["typosquat_of"],
            "maint_changed_days": p["maint_changed_days"] if p["maint_changed_days"] < 900 else None,
            "advisories": [{"id": c["id"], "sev": c["sev"], "fixed_in": c["fixed_in"],
                            "reachable": c["reachable"]} for c in p["cves"]],
            "deprecated": p["deprecated"], "copyleft": f["copyleft"]}


def scan_fleet(rules: list[dict]) -> list[dict]:
    return [scan_repo(n, r["manifest"], r["eco"], rules, r["distributed"]) for n, r in REPOS.items()]
