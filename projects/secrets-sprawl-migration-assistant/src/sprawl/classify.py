"""Group findings into secrets, then score exposure and decide whether rotation is needed. Every point has a source."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from .data import AS_OF
from .scan import Finding, scan_customer

KIND_POINTS = {"aws_access_key": 4, "aws_secret_key": 4, "private_key": 4, "github_token": 3, "stripe_live": 3,
               "db_url": 3, "password": 3, "stripe_test": 1, "slack_token": 2, "webhook_secret": 2,
               "signing_secret": 2, "mail_api_key": 2, "api_key": 2, "api_token": 2}
DEPLOY_KINDS = {"aws_access_key", "aws_secret_key", "github_token", "api_token"}
LEVELS = [(9, "critical"), (7, "high"), (4, "medium"), (0, "low")]


INFRA_PREFIXES = ("k8s/", ".github/", ".gitlab-ci", "docker-compose")


def team_of(c: dict[str, Any], path: str) -> str | None:
    bare = path.split("@")[0]
    for prefix, team in c["owners"]:
        if bare.startswith(prefix):
            return team
    return None


def is_infra(path: str) -> bool:
    return path.startswith(INFRA_PREFIXES)


def _days(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def build_groups(c: dict[str, Any]) -> list[dict[str, Any]]:
    scans = scan_customer(c)
    finds: list[Finding] = scans["repo"] + scans["history"] + scans["runtime"]
    fp_team: dict[str, str] = {}
    key_team: dict[str, str] = {}
    for f in finds:
        t = team_of(c, f.file)
        if t and not is_infra(f.file):
            fp_team.setdefault(f.fp, t)
            key_team.setdefault(f.key, t)
    hist_date = {h["sha"]: h["date"] for h in c["history"]}
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for f in finds:
        own = team_of(c, f.file)
        team = (own if own and not is_infra(f.file) else fp_team.get(f.fp) or key_team.get(f.key) or own or "unowned")
        g = groups.setdefault((team, f.key), {"path": f"/{team}/{f.key}", "team": team, "key": f.key, "kind": f.kind,
                                              "envs": {}, "sources": []})
        e = g["envs"].setdefault(f.env, {"fp": f.fp, "assumed": f.env_assumed})
        if e["fp"] != f.fp:
            e.setdefault("also", set()).add(f.fp)
        sha = f.file.split("@")[1] if "@" in f.file else None
        g["sources"].append({"file": f.file, "line": f.line, "origin": f.source, "tracked": f.tracked, "env": f.env,
                             "fp": f.fp, "masked": f.masked, "date": hist_date.get(sha or "", ""), "id": f.id})
    fp_locs: dict[str, set[str]] = defaultdict(set)
    fp_envs: dict[str, set[str]] = defaultdict(set)
    for g in groups.values():
        for s in g["sources"]:
            fp_locs[s["fp"]].add(g["path"])
            fp_envs[s["fp"]].add(s["env"])
    out = []
    for g in groups.values():
        out.append(_score(g, fp_locs, fp_envs))
    out.sort(key=lambda g: (-g["score"], g["path"]))
    return out


def _score(g: dict[str, Any], fp_locs: dict[str, set[str]], fp_envs: dict[str, set[str]]) -> dict[str, Any]:
    reasons: list[dict[str, Any]] = []

    def add(code: str, pts: int, detail: str, src: str) -> None:
        reasons.append({"code": code, "points": pts, "detail": detail, "source": src})

    srcs = g["sources"]
    add("kind", KIND_POINTS.get(g["kind"], 2), f"{g['kind'].replace('_', ' ')}", f"{srcs[0]['file']}:{srcs[0]['line']}")
    if "prod" in g["envs"]:
        add("prod", 2, "used in production" + (" (assumed: file name gives no environment)" if g["envs"]["prod"]["assumed"] else ""),
            next(f"{s['file']}:{s['line']}" for s in srcs if s["env"] == "prod"))
    tracked = [s for s in srcs if s["tracked"]]
    if tracked:
        cur = [s for s in tracked if "@" not in s["file"]]
        if cur:
            add("committed", 3, "committed in a tracked file", f"{cur[0]['file']}:{cur[0]['line']}")
        else:
            h = tracked[0]
            add("history", 3, f"removed from the tree but still readable in git history (commit {h['file'].split('@')[1]}); "
                              "deleting the file does not undo the exposure", f"{h['file']}:{h['line']}")
        if cur and any("@" in s["file"] for s in tracked):
            h = next(s for s in tracked if "@" in s["file"])
            add("history", 0, f"also readable in git history (commit {h['file'].split('@')[1]})", f"{h['file']}:{h['line']}")
    shared = set()
    for s in srcs:
        shared |= {p for p in fp_locs[s["fp"]] if p != g["path"]}
    multi_env = any(len(fp_envs[s["fp"]]) > 1 for s in srcs)
    if shared or multi_env:
        where = sorted(shared) or ["another environment"]
        fpl = next(s for s in srcs if shared or len(fp_envs[s["fp"]]) > 1)
        add("reuse", 2, "the same value is used in " + ", ".join(where) +
            (f" and in {', '.join(sorted(fp_envs[fpl['fp']]))}" if multi_env else ""), f"{fpl['file']}:{fpl['line']}")
    ages = [_days(s["date"], AS_OF) for s in srcs if s["date"]]
    if ages and max(ages) >= 365:
        add("age", 1, f"first committed {max(ages)} days ago", next(f"{s['file']}:{s['line']}" for s in srcs if s["date"]))
    score = sum(r["points"] for r in reasons)
    level = next(name for floor, name in LEVELS if score >= floor)
    exposed = bool(tracked)
    if exposed and (score >= 7 or multi_env or shared):
        rotation = "required"
    elif exposed and score >= 4:
        rotation = "recommended"
    else:
        rotation = "none"
    current = [s for s in srcs if "@" not in s["file"] or s["origin"] != "git history"]
    deploy = any(".github/workflows" in s["file"] or ".gitlab-ci" in s["file"] for s in srcs) and g["kind"] in DEPLOY_KINDS
    return {**g, "envs": {k: {"fp": v["fp"], "assumed": v["assumed"]} for k, v in g["envs"].items()},
            "score": score, "level": level, "rotation": rotation, "reasons": reasons, "import": bool(current),
            "deploy_credential": deploy}
