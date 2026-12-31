"""Cutover plan, Service Desk runbook and Terraform import blocks for one workload."""
from .rehearse import counted, order


def plan(w, done):
    good, _ = counted(w, done)
    left = order(w, good)
    lines = [f"CUTOVER PLAN: {w['name']} ({w['cloud']})", ""]
    lines += [f"Done: {s['title']}" for s in w["steps"] if s["id"] in good]
    lines += [f"{n}. {s['title']}\n   {s['how']}" for n, s in enumerate(left, 1)]
    lines += ["", "Then remove the provider's access, watch for 7 days, and keep a signed note of what was removed." if not left else "Do not remove the provider's access until every step above is done."]
    return "\n".join(lines)


def runbook(w):
    lines = [f"SERVICE DESK RUNBOOK: {w['name']}", f"Runs on: {w['cloud']}, {w['runs']}", ""]
    lines += [f"- {d}" for d in w["desk"]]
    return "\n".join(lines + ["", "Escalate to the cloud engineer on call with the time, the user and what was already tried."])


def imports(w):
    return "\n\n".join(f'import {{\n  to = {to}\n  id = "{ident}"\n}}' for to, ident in w["imports"]) + "\n"
