"""Deterministic checks. An artefact is ready only when every check passes."""
from __future__ import annotations

import json
import re
from typing import Any

from .data import ENVS
from .plan import apply_patches, build_plan
from .scan import scan_customer, scan_text

FETCH_MIN = 0.95


def _check(name: str, ok: bool, detail: str, sources: list[str] | None = None) -> dict[str, Any]:
    return {"check": name, "ok": ok, "detail": detail, "sources": sources or []}


def order_problems(manifest: list[dict[str, Any]], order: list[str]) -> list[str]:
    need = {m["path"]: m for m in manifest if m["rotation"] != "none"}
    pos = {p: i for i, p in enumerate(order)}
    bad = [f"{p} is missing from the rotation order" for p in need if p not in pos]
    for p, m in need.items():
        if m["embeds"] and m["embeds"] in pos and p in pos and pos[m["embeds"]] > pos[p]:
            bad.append(f"{p} is rotated before {m['embeds']} which it embeds")
        if m["deploy_credential"] and p in pos:
            later = [q for q in need if q in pos and not need[q]["deploy_credential"] and pos[q] > pos[p]]
            if later:
                bad.append(f"deploy credential {p} is rotated before {later[0]}")
    if len(order) != len(set(order)):
        bad.append("a secret appears twice in the order")
    return bad


def poc_rate(log: list[str]) -> tuple[int, int]:
    codes = [m.group(1) for line in log if (m := re.search(r"\s(\d{3})\s", line))]
    return sum(1 for x in codes if x == "200"), len(codes)


def validate(c: dict[str, Any], plan: dict[str, Any] | None = None, *, log: list[str] | None = None) -> dict[str, Any]:
    plan = plan or build_plan(c)
    man, groups = plan["manifest"], plan["groups"]
    scans = scan_customer(c)
    allf = scans["repo"] + scans["history"] + scans["runtime"]
    checks = []

    paths = {m["path"]: m for m in man}
    missing = [f"{f.file}:{f.line}" for f in allf
               if not any(g["path"] in paths and g["envs"].get(f.env, {}).get("fp") == f.fp
                          for g in groups for s in g["sources"] if s["id"] == f.id)]
    checks.append(_check("coverage", not missing, f"{len(allf)} findings, every one maps to a manifest entry"
                         if not missing else f"{len(missing)} finding(s) not in the manifest", missing[:5]))

    blob = json.dumps({"m": man, "p": plan["patches"], "r": plan["rotation"]})
    leaked = sorted({f.id for f in allf if f.value and f.value in blob})
    checks.append(_check("no_plaintext", not leaked, "no secret value appears in the manifest, patches or order"
                         if not leaked else f"{len(leaked)} raw value(s) found in the artefact"))

    dup = len(man) - len(paths)
    bad_own = [m["path"] for m in man if m["team"] == "unowned" or not m["environments"]
               or any(e not in ENVS for e in m["environments"])]
    checks.append(_check("ownership", not dup and not bad_own,
                         "every secret has an owning team and a known environment, no duplicate paths"
                         if not dup and not bad_own else f"{dup} duplicate path(s); unowned or unplaced: {bad_own[:3]}", bad_own[:3]))

    order = [s["path"] for s in plan["rotation"]]
    prob = order_problems(man, order) + ([f"cycle among {plan['cyclic']}"] if plan["cyclic"] else [])
    checks.append(_check("rotation_order", not prob, f"{len(order)} rotations in a valid order: dependencies first, "
                         "deploy credentials last" if not prob else "; ".join(prob[:2]), prob[:3]))

    repl = {(p["file"], p["line"]): p["after"] for p in plan["patches"]}
    patched = apply_patches(c["files"], [f for f in scans["repo"] if f.tracked], repl)
    left = [f"{f.file}:{f.line}" for p, t in patched.items() if p in c["tracked"] for f in scan_text(p, t)]
    checks.append(_check("post_patch_scan", not left, "after applying the patches a rescan of the tree finds no secret"
                         if not left else f"{len(left)} secret(s) remain after patching", left[:5]))

    scope = c["identity_scope"]
    out_of_scope = [m["path"] for m in man if m["action"] == "import" and not any(m["path"].startswith(s + "/") for s in scope)]
    checks.append(_check("identity_scope", not out_of_scope,
                         f"the pipeline identity can read all {sum(1 for m in man if m['action'] == 'import')} imported paths"
                         if not out_of_scope else f"the pipeline identity (folders {', '.join(scope)}) cannot read "
                         f"{len(out_of_scope)} imported path(s)", out_of_scope[:4]))

    ok, total = poc_rate(log if log is not None else c["poc_log"])
    rate = ok / total if total else 0.0
    checks.append(_check("poc_fetch", rate >= FETCH_MIN, f"{ok} of {total} recorded fetches succeeded ({rate:.0%}; "
                         f"{FETCH_MIN:.0%} needed)", []))
    return {"ready": all(k["ok"] for k in checks), "checks": checks, "failing": [k["check"] for k in checks if not k["ok"]]}
