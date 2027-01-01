"""Turns the decisions into an ordered release plan: files, commands and messages, ready to copy."""

import json
import re
from datetime import datetime

SAFE = re.compile(r"[\w./@:+-]+")


def quote(text: str) -> str:
    """One shell word. Names come from a visitor's files."""
    text = "".join(c for c in text if c.isprintable())
    return text if SAFE.fullmatch(text) else "'" + text.replace("'", "'\\''") + "'"


def clock(iso: str | None) -> str:
    return datetime.fromisoformat(iso).strftime("%a %d %b, %H:%M UTC") if iso else "time not known"


def plain(value) -> str:
    return "not set" if value is None else value if isinstance(value, str) else json.dumps(value)


def moved_blocks(rename: list[dict]) -> str:
    blocks = "\n".join(f"moved {{\n  from = {r['from']}\n  to   = {r['to']}\n}}" for r in rename)
    inner = "\n".join("    " + line if line else line for line in blocks.split("\n"))
    return (
        'generate "moved" {\n  path      = "moved.tf"\n  if_exists = "overwrite_terragrunt"\n'
        f"  contents  = <<-EOT\n{inner}\n  EOT\n}}"
    )


def override_file(rules: dict) -> str:
    return json.dumps(rules, indent=2)


def _job_line(j: dict) -> str:
    changes = ", ".join(f"{c['path']}: {plain(c['from'])} → {plain(c['to'])}" for c in (j["fix"] or {})["changes"])
    return f"{j['name']} (job {j['job_id']}): {changes}"


def _job_command(unit: dict, j: dict) -> str:
    number = int(j["job_id"]) if j["job_id"].isascii() and j["job_id"].isdigit() else j["job_id"]
    body = {"job_id": number, "new_settings": j["fix"]["patch"]}
    profile = unit["unit"].removesuffix("/cluster-policies").rsplit("/", 1)[-1]
    return f"databricks jobs update --profile {quote(profile)} --json {quote(json.dumps(body))}"


def _live(unit: dict) -> list[dict]:
    return [j for j in unit["jobs"] if j["status"] == "refused" and not j["paused"]]


def _wanted(j: dict) -> str:
    """What the owner has to do, from the chosen fix or from the findings."""
    fix = j["fix"]
    if fix and fix["state"] == "ready":
        return _job_line(j)
    parts = [f"{f['path']}: {f['reason']}" for f in j["findings"] if f["state"] == "refused"]
    return f"{j['name']} (job {j['job_id']}): {' '.join(parts)}"


def _edits(units: list[dict]) -> list[dict]:
    items = []
    for u in units:
        if u["moved"] and u["rename"]:
            items.append({"title": f"{u['unit']}: add to terragrunt.hcl", "code": moved_blocks(u["rename"])})
        if u["keep_access"] and u["lost_access"]:
            names = ", ".join(u["lost_access"])
            items.append({"title": f"{u['unit']}: put {names} back on the list of who may use the policy", "code": ""})
        if u["route"] == "override":
            for rules in u["override"].values():
                title = f"{u['unit']}: add to jobs-policy.override.json"
                items.append({"title": title, "code": override_file(rules)})
    return items


def _apply(units: list[dict]) -> list[dict]:
    items = []
    for name, wave in (("Test workspaces", False), ("Production", True)):
        chosen = [u for u in units if u["production"] is wave]
        if not chosen:
            continue
        flags = " \\\n".join(f"  --queue-include-dir {quote(u['unit'])}" for u in chosen)
        code = f"terragrunt run --all --queue-strict-include \\\n{flags} \\\n  -- apply"
        starts = [(j["first"], j["name"]) for u in chosen for j in u["jobs"]
                  if j["first"] and not j["paused"] and j["status"] != "untouched"]  # fmt: skip
        watch = ""
        if starts:
            first, job = min(starts)
            watch = f"The first job to start on the new rules is {job}, {clock(first)}. Watch it before you go on."
        items.append({"title": f"{name}: {len(chosen)}", "text": watch, "code": code})
    return items


def release(units: list[dict], errors: list[dict]) -> list[dict]:
    """Steps of {title, text, items}; each item is {title, text?, code?}."""
    go = [u for u in units if u["route"] != "hold"]
    held = [u for u in units if u["route"] == "hold"]
    steps = []
    edits = _edits(go)
    if edits:
        code = "terragrunt run --all --json-out-dir plans -- plan"
        steps.append({
            "title": "Change the code, plan again, check again",
            "text": "The plan you have now does not contain these edits. Do not apply it.",
            "items": [*edits, {"title": "Then make the new plan and run this check on it", "code": code}],
        })  # fmt: skip
    first = [(u, j) for u in go if u["route"] == "fix_first" for j in _live(u)]
    if first:
        steps.append({
            "title": "Change these jobs before the apply",
            "text": "Each new setting passes the policy that is live today and the new one.",
            "items": [{"title": _job_line(j), "text": "Already merged by its team."} if j["bundle"]
                      else {"title": _job_line(j), "code": _job_command(u, j)} for u, j in first],
        })  # fmt: skip
    if go:
        text = "Run from the folder above the unit folders. Stop if a wave fails."
        steps.append({"title": "Apply", "text": text, "items": _apply(go)})
    later = []
    for u in (u for u in go if u["route"] == "override"):
        for j in _live(u):
            ready = j["fix"] and j["fix"]["state"] == "ready"
            if j["bundle"]:
                team = u["team"] or "its team"
                how = f"Managed by a bundle: {team} has to change it there. A deploy undoes an edit in the workspace."
                later.append({"title": _wanted(j), "text": how})
            elif ready:
                later.append({"title": _wanted(j), "code": _job_command(u, j)})
            else:
                later.append({"title": _wanted(j), "text": "Choose a fix on the workspace page."})
        text = "Plan, run this check and apply once more. Until then the wider rules stay live."
        later.append({"title": f"{u['unit']}: then delete the added override entries", "text": text})
    if later:
        steps.append({"title": "After the apply, close the override", "text": "", "items": later})
    notes = [{"title": f"{u['unit']}: {j['name']}", "text": "Paused. The new rules refuse it when somebody resumes it."}
             for u in go for j in u["jobs"] if j["status"] == "refused" and j["paused"]]  # fmt: skip
    if notes:
        steps.append({"title": "Tell the owners of paused jobs", "text": "", "items": notes})
    if held or errors:
        items = [{"title": u["unit"], "text": " ".join(held_because(u))} for u in held]
        items += [{"title": e["unit"], "text": e["error"]} for e in errors]
        steps.append({"title": "Not in this release", "text": "", "items": items})
    return steps


def held_because(u: dict) -> list[str]:
    if u["asked"] == "hold":
        return ["Held by your choice."]
    if u["asked"]:
        return ["The route you chose is not open.", *u["why_not"][u["asked"]]]
    return u["why_not"]["as_is"]


def markdown(steps: list[dict]) -> str:
    out = ["# Release plan: cluster policies", ""]
    for n, step in enumerate(steps, 1):
        out += [f"## {n}. {step['title']}", ""]
        if step["text"]:
            out += [step["text"], ""]
        for item in step["items"]:
            out.append(f"- {item['title']}")
            if item.get("text"):
                out.append(f"  {item['text']}")
            if item.get("code"):
                out += ["", "  ```", *("  " + line for line in item["code"].split("\n")), "  ```", ""]
        out.append("")
    return "\n".join(out).rstrip() + "\n"
