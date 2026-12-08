"""Release plan note: code writes the table and the numbers, the model writes the rationale
and risks, and its text is rejected if it cites a number or package the code did not compute."""

from __future__ import annotations

import copy
import re

from releng import llm
from releng.data import Env
from releng.detect import detect
from releng.planner import apply_ops, plan

SYSTEM = ("You are a release engineer for a reproducible build system. Use only the facts "
          "given. Do not invent numbers, versions, advisory ids or package names. Be terse.")


def facts(env: Env) -> dict:
    changes = plan(env)
    after = copy.deepcopy(env)
    for c in changes:
        apply_ops(after, c.ops)
    advs = sorted({f["advisory"] for f in detect(env) if "advisory" in f})
    return {"before": len(detect(env)), "after": len(detect(after)), "advisories": advs,
            "changes": [c.to_dict() for c in changes], "closure": len(env.pkgs),
            "worst_pct": max((c.blast["pct"] for c in changes), default=0.0),
            "worst_title": max(changes, key=lambda c: c.blast["pct"]).title if changes else ""}


def table(f: dict) -> list[dict]:
    rows = []
    for c in f["changes"]:
        for pkg in dict.fromkeys(o["pkg"] for o in c["ops"]):
            ops = {o["field"]: o for o in c["ops"] if o["pkg"] == pkg}
            v = ops.get("version")
            rows.append({"change": c["id"], "pkg": pkg,
                         "from": v["from"] if v else "unchanged",
                         "to": v["to"] if v else "unchanged",
                         "fix": ", ".join(c["resolves"]),
                         "rebuilds": c["blast"]["rebuilt"],
                         "lock_ok": all(r["ok"] for r in c["provenance"] if r["pkg"] == pkg)})
    return rows


def prompt_text(f: dict) -> str:
    items = "; ".join(f"{r['pkg']} {r['from']} to {r['to']} ({r['fix']}, "
                      f"{r['rebuilds']} dependents rebuild)" for r in table(f))
    return (f"Dependency closure of {f['closure']} packages with {f['before']} findings; "
            f"advisories {', '.join(f['advisories'])}. Plan: {items}. After the plan "
            f"{f['after']} findings remain. The largest change disturbs {f['worst_pct']}% "
            f"of the closure. Write 2 sentences of rationale about risk removed and rebuild "
            f"cost. Then 3 one-line risks starting with '- ': rebuilt dependents, a floating "
            f"spec now pinned, an unsigned source replaced.")


def offline_text(f: dict) -> str:
    return (f"Rationale: the plan clears {f['before']} findings and leaves {f['after']}, "
            f"including the advisories {', '.join(f['advisories'])}. The widest change "
            f"disturbs {f['worst_pct']}% of the {f['closure']}-package closure, so it ships "
            f"as its own reviewed change.\n"
            "- Every dependent of an upgraded package rebuilds, so cache misses and CI time "
            "rise for that change.\n"
            "- A pinned spec stops picking up new releases on its own: someone must own the "
            "next bump.\n"
            "- Replacing an unsigned source changes where the bytes come from: confirm the "
            "signed cache really has the version.")


_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_WORD = re.compile(r"\b[a-z][a-z0-9]*(?:-[a-z0-9]+)+\b")


def grounded(text: str, prompt: str, env: Env) -> tuple[bool, str]:
    body = re.sub(r"(?m)^\s*\d+[.)]\s*", "", text).lower()
    allowed = {float(x.replace(",", "")) for x in _NUM.findall(prompt)}
    for x in _NUM.findall(body):
        if float(x.replace(",", "")) not in allowed:
            return False, f"cites {x}, which the planner did not compute"
    known = set(env.pkgs)
    firsts = {n.split("-")[0] for n in known}
    for w in _WORD.findall(body):
        if w.split("-")[0] in firsts and w not in known and w not in prompt.lower():
            return False, f"names unknown package {w}"
    if re.search(r"\b(no|zero|without)\s+(risk|rebuild)", body):
        return False, "claims no risk, the planner computed rebuilds"
    if len(body) < 60:
        return False, "answer too short"
    return True, "ok"


def draft(env: Env, visitor: str = "") -> dict:
    f = facts(env)
    if not f["changes"]:
        return {"plan": [], "before": f["before"], "after": f["after"], "grounding_prompt": "",
                "prose": "Nothing left to change: the closure has no findings.",
                "source": {"kind": "deterministic", "tier": "offline", "model": "",
                           "label": "nothing to plan, no model asked"}}
    prompt = prompt_text(f)
    source = {"kind": "deterministic", "tier": "offline", "label":
              "deterministic template: no model answered" if not llm.configured()
              else "deterministic template: gateway offline tier or unreachable", "model": ""}
    prose = offline_text(f)
    got = llm.complete(SYSTEM, prompt, visitor)
    if got:
        ok, why = grounded(got.text, prompt, env)
        if ok:
            prose = got.text
            label = got.label or ("free hosted model" if got.tier != "cache" else "cached answer")
            source = {"kind": "llm", "tier": got.tier, "label": label, "model": got.model}
        else:
            source = {"kind": "deterministic", "tier": got.tier, "label":
                      f"model answer rejected by the grounding check ({why}); template shown",
                      "model": got.model}
    return {"plan": table(f), "before": f["before"], "after": f["after"], "prose": prose,
            "source": source, "grounding_prompt": prompt}
