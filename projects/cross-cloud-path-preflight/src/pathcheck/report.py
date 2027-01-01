"""Puts the three ways forward side by side, and writes the change record."""

from .check import GOOD, check
from .plan import Plan, read_plan, sample_plan
from .repair import hold_back, repair

PLACES = (
    "azurerm_subnet", "aws_subnet", "aws_instance", "aws_lambda_function", "aws_lb", "aws_network_interface",
    "azurerm_private_endpoint", "azurerm_linux_virtual_machine", "azurerm_windows_virtual_machine", "azurerm_network_interface",
)  # fmt: skip


def plan_of(doc) -> Plan:
    return read_plan(sample_plan() if doc is None else doc)


def report(plan: Plan, paths, changes) -> dict:
    out = check(plan, paths, changes)
    total = len(out["paths"])
    bad = [p for p in out["paths"] if p["verdict"] not in GOOD]
    ways = {"planned": {"good": total - len(bad), "total": total}, "safe": None, "repair": None}
    if bad or any(f["level"] == "refused" for f in out["findings"]):
        ways["repair"] = {**repair(plan, paths, changes), "total": total}
        ways["repair"]["good"] = total - len(ways["repair"]["left"])
        if any(p["verdict"] in ("breaks", "opens") for p in bad):
            safe = hold_back(plan, paths, changes)
            ways["safe"] = {**safe, "good": total - len(safe["lost"]), "total": total}
    out["ways"] = ways
    for row in out["changes"]:
        a = row["address"]
        edited = changes.get(a) or {}
        row["held"] = bool(edited.get("hold"))
        row["edited"] = "values" in edited
        row["values"] = edited.get("values") or (plan.after[a].values if a in plan.after else None)
    known = {c["address"] for c in out["changes"]}
    out["extra"] = [{"address": a, "type": c.get("type") or plan.after[a].type, "new": a not in plan.after} for a, c in changes.items() if a not in known]
    out["places"] = sorted({a for e in (plan.before, plan.after) for a, r in e.items() if r.type in PLACES})
    return out


WORD = {
    "works": "stays open",
    "shut": "stays closed",
    "breaks": "BREAKS",
    "opens": "OPENS",
    "missing": "new, does not work",
    "broken": "was already broken",
    "stays_open": "was already open",
    "unsure": "cannot tell",
}


def record(plan: Plan, paths, changes) -> str:
    """The change record: what was checked, what was decided, what to write in the code, what to test afterwards."""
    from .repair import render

    r = check(plan, paths, changes)
    c = r["counts"]
    good = sum(p["verdict"] in GOOD for p in r["paths"])
    lines = [
        "# Change record: network paths",
        "",
        f"Terraform {plan.terraform_version or '(version not given)'} plan: {c['create']} to add, {c['update']} to change, {c['delete']} to destroy, {c['replace']} to replace"
        + (f", and {r['other_changes']} changes this check does not look at." if r["other_changes"] else "."),
        f"Result: {good} of {len(r['paths'])} written paths are as they should be. "
        + {"go": "No written path stands in the way.", "stop": "Do not apply.", "look": "Look at the open points first.", "no_paths": "No paths were written down, so nothing is approved."}[r["decision"]],
        "These answers are worked out from the plan. They are not a measurement of the running network.",
        "",
        "## Paths",
        "",
        "| Path | From | To | Port | Should be | After the change | Why |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in r["paths"]:
        cells = [p["name"], ", ".join(p["from"]), p["to"], str(p["port"]), p["want"], "works, new" if p["new"] and p["verdict"] == "works" else WORD[p["verdict"]], p["after"]["text"]]
        lines.append("| " + " | ".join(x.replace("|", "/").replace("\n", " ") for x in cells) + " |")
    held = [a for a, x in changes.items() if x.get("hold")]
    edits = [(a, x) for a, x in changes.items() if "values" in x]
    if held:
        lines += ["", "## Held back from this change", "", *[f"- {a}" for a in held]]
    if edits:
        lines += ["", "## Edits to the code before it is applied", ""]
        for a, x in edits:
            old = plan.after.get(a) or plan.before.get(a)
            lines += ["```hcl" if old is None else "```diff", render(plan, a, x.get("type") or old.type, old.values if old else None, {**({"id": old.values.get("id")} if old else {}), **x["values"]}), "```"]
    if r["findings"]:
        lines += ["", "## Known points", "", *[f"- {f['text']}" for f in r["findings"]]]
    if r["unlisted"]:
        lines += ["", "## Paths that change and that nobody wrote down", ""]
        lines += [f"- {u['from_name']} to {u['to_name']}, port {', '.join(map(str, u['ports']))}: {u['today']} today, {u['after']} after. {u['why']}" for u in r["unlisted"]]
    if r["not_read"]:
        lines += ["", "## Network resources this check does not follow", "", *[f"- {n['address']} ({n['action']})" for n in r["not_read"]]]
    if r["paths"]:
        lines += ["", "## Test after the apply", "", "Run from a machine at the start of each path, or beside it with the same security groups. Open paths connect; closed ones time out.", ""]
        for p in r["paths"]:
            t = p["after"]["trace"] or p["today"]["trace"] or {}
            host = p["to"] if "." in p["to"] and not p["to"].startswith(("aws_", "azurerm_", "module.")) else t.get("target") or p["to"]
            lines.append(f"- {', '.join(p['from'])}: `nc -vz -w 5 {host} {p['port']}` should {'connect' if p['want'] == 'open' else 'time out'}")
    return "\n".join(lines) + "\n"
