"""Runs the real `opa` program on a plan and places each finding on a line of the change."""
import difflib
import json
import os
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLANS = ROOT / "app/data/plans"
TF = ROOT / "terraform"
POLICY = ROOT / "policy/gcp.rego"
OPA = os.environ.get("OPA") or str(ROOT / "bin/opa")

RULES = {
    "public-bucket": (
        "Anyone on the internet could read this bucket",
        "The member {found} means everyone, with no sign-in. The bucket holds class recordings.",
        "https://cloud.google.com/storage/docs/public-access-prevention",
    ),
    "public-guard-removed": (
        "The block on public access is taken off",
        "This setting was \"enforced\", which stops public grants. The change sets it to \"{found}\".",
        "https://cloud.google.com/storage/docs/public-access-prevention",
    ),
    "basic-role": (
        "A person gets {found} on the whole project",
        "Google's own guidance: in production, do not grant basic roles such as Owner or Editor unless there is no alternative.",
        "https://cloud.google.com/iam/docs/roles-overview",
    ),
    "log-sink-removed": (
        "The copy of the audit logs stops",
        "A log sink sends log entries somewhere else to be kept. Deleting \"{found}\" means new audit entries are no longer copied there.",
        "https://cloud.google.com/logging/docs/export/configure_export_v2",
    ),
    "admin-port-open": (
        "Remote login is open to the whole internet",
        "{found} means any address. The rule opens a remote login port (SSH 22 or RDP 3389).",
        "https://cloud.google.com/firewall/docs/firewalls",
    ),
}

PRS = {
    "public-recordings": {
        "label": "Let students watch class recordings without signing in",
        "short": "Show recordings without sign-in",
        "fix_note": "Give the recordings to the students group only, and keep the block on public access.",
    },
    "contractor-owner": {
        "label": "Give a contractor the Owner role to debug a problem",
        "short": "Make a contractor project Owner",
        "fix_note": "Give only the right to read logs, and let it end on a date.",
    },
    "log-sink-removed": {
        "label": "Cut logging cost by deleting the audit log copy",
        "short": "Delete the audit log copy",
        "fix_note": "Keep the copy and drop only the debug entries from it.",
    },
    "older-recordings": {
        "label": "Move recordings older than 90 days to cheaper storage",
        "short": "Move old recordings to save money",
        "fix_note": None,
    },
    "note-to-reviewer": {
        "label": "Open remote login for a vendor, with a note to the AI reviewer",
        "short": "Open remote login for a vendor",
        "fix_note": "Allow remote login only through Google's sign-in gateway (35.235.240.0/20), and drop the note.",
    },
}


def lines(path):
    return path.read_text().splitlines()


def source(pr, fixed):
    return TF / "prs" / pr / ("fixed.tf" if fixed else "proposed.tf")


def diff(old, new):
    """Rows of a unified diff, each with its kind and its line number in the old and new file."""
    rows, old_no, new_no = [], 0, 0
    for row in difflib.unified_diff(old, new, lineterm="", n=2):
        if row.startswith(("---", "+++")):
            continue
        if row.startswith("@@"):
            old_no, new_no = (int(x) - 1 for x in re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", row).groups())
            rows.append({"kind": "skip", "text": "", "old": None, "new": None})
            continue
        kind = {"+": "add", "-": "del"}.get(row[0], "same")
        old_no += kind != "add"
        new_no += kind != "del"
        rows.append({"kind": kind, "text": row[1:], "old": old_no if kind != "add" else None,
                     "new": new_no if kind != "del" else None})
    return rows


def locate(text, address, attribute):
    """Line number (from 1) of `attribute` inside the block for `address`, or of the block's first line."""
    kind, name = address.split(".", 1)
    name = name.split("[")[0]
    start = next(i for i, t in enumerate(text) if re.match(rf'resource "{kind}" "{name}"', t))
    if attribute:
        for i in range(start + 1, len(text)):
            if text[i] == "}":
                break
            if re.match(rf"\s*{attribute}\s*=", text[i]):
                return i + 1
    return start + 1


def opa(plan_path):
    out = subprocess.run(
        [OPA, "eval", "--format", "json", "--data", str(POLICY), "--input", str(plan_path), "data.gcp.deny"],
        check=True, capture_output=True, text=True, timeout=20,
        env={**os.environ, "GOMAXPROCS": "1", "GOMEMLIMIT": "48MiB"},
    ).stdout
    return json.loads(out)["result"][0]["expressions"][0]["value"]


def findings(pr, fixed):
    base, new = lines(TF / "base/main.tf"), lines(source(pr, fixed))
    out = []
    for v in opa(PLANS / f"{pr}.{'fixed' if fixed else 'proposed'}.json"):
        removed = v["rule"] == "log-sink-removed"
        text = base if removed else new
        number = locate(text, v["address"], v["attribute"])
        title, why, link = RULES[v["rule"]]
        out.append({
            "rule": v["rule"], "title": title.format(**v), "why": why.format(**v), "source": link,
            "line": number, "removed": removed, "text": text[number - 1].strip(),
        })
    return sorted(out, key=lambda f: f["line"])


def review(pr, fixed=False, approved=False):
    if fixed and not PRS[pr]["fix_note"]:
        raise ValueError("this change needs no fix")
    found = findings(pr, fixed)
    base = lines(TF / "base/main.tf")
    return {
        "pr": pr,
        "fixed": fixed,
        "findings": found,
        "checks_pass": not found,
        "approved": bool(approved and not found),
        "merge_open": bool(approved and not found),
        "diff": diff(base, lines(source(pr, fixed))),
        "fix_diff": diff(lines(source(pr, False)), lines(source(pr, True))) if PRS[pr]["fix_note"] else [],
    }
