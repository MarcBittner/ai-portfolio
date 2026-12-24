"""The change record for the authorizing official, written from one assessment."""

import datetime as dt
import hashlib

from .controls import CAUSED, assess

DAYS = {"High": 30, "Moderate": 90, "Low": 180}
NAMES = {"task": "task-definition.json", "tf": "platform.tf", "k8s": "manifests.yaml"}
VERDICTS = {
    "stop": "Do not cut over",
    "accept": "Cut over only with a signed acceptance of the open items",
    "ready": "Ready for the cutover review",
}
RESULT_WORDS = {
    "carried": "Carried over", "changed": "Holds, new wording", "lost": "Lost in the move", "new_ok": "New duty, covered",
    "new_gap": "New duty, open", "unknown": "Not shown in the files", "already_open": "Open before the move",
    "improved": "Better than before",
}


def _where(cites):
    return ", ".join(f"{NAMES[c['file']]}:{c['line']}" for c in cites) or "no line"


def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def write(files, workload=None, today=None):
    today = today or dt.datetime.now(dt.UTC).date()
    r = assess(files["task"], files["tf"], files["k8s"], workload)
    open_rows = [c for c in r["controls"] if c["result"] in (*CAUSED, "already_open")]
    blocked = [c for c in r["connections"] if c["eks"] != "open"]
    out = [
        f"# Security impact analysis: {r['service']}, ECS Fargate to EKS",
        "",
        f"Date: {today.isoformat()}",
        f"Decision proposed: {VERDICTS[r['verdict']]}",
        f"Workload: {r['workload']} in namespace {r['namespace']}, cluster {r['cluster']}",
        "",
        "## Files assessed",
        "",
        *[f"- {NAMES[k]}  sha256 {hashlib.sha256(files[k].encode()).hexdigest()}" for k in NAMES],
        "",
        "## What changes in the boundary",
        "",
        ("An EKS control plane and customer-run EC2 nodes enter the authorization boundary. The Fargate host, which AWS runs and "
         "patches, leaves it for this service."),
        "",
        "## Controls",
        "",
        "| Control | Requirement | Result | On EKS | Evidence |",
        "|---|---|---|---|---|",
        *[f"| {c['control']} | {_cell(c['title'])} | {RESULT_WORDS[c['result']]} | {_cell(c['eks']['why'])} | "
          f"{_where(c['eks']['cites'])} |" for c in r["controls"]],
        "",
        "## Sentences for the security plan",
        "",
    ]
    fit = [c for c in r["controls"] if c["result"] not in (*CAUSED, "already_open") and c["sentence"]]
    out += [f"- {c['control']}: {c['sentence']}" for c in fit] or ["- None. No control can be claimed yet."]
    out += ["", "## Open items for the POA&M", ""]
    if open_rows:
        out += ["| Control | Weakness | Risk | Planned change | Due |", "|---|---|---|---|---|"]
        out += [f"| {c['control']} | {_cell(c['eks']['why'])} | {c['risk']} | {_cell(c['change'])} | "
                f"{(today + dt.timedelta(days=DAYS[c['risk']])).isoformat()} |" for c in open_rows]
    else:
        out.append("None.")
    if blocked:
        out += ["", "## Connections that would fail or are not settled", ""]
        out += [f"- {c['title']}: {c['eks']}. {c['why']}" for c in blocked]
    if r["notes"]:
        out += ["", "## Not settled by these files", "", *[f"- {n}" for n in r["notes"]]]
    out += ["", "## Commands that collect the live proof after the change", "", "```sh"]
    out += [f"# {c['control']} {c['title']}\n{c['evidence']}" for c in r["controls"]]
    out += ["```", "", "## Signatures", "", "System owner: ____________________  Date: __________", "",
            "Information system security officer: ____________________  Date: __________", "",
            "Authorizing official: ____________________  Date: __________", ""]
    return {"markdown": "\n".join(out), "verdict": r["verdict"], "open": len(open_rows)}
