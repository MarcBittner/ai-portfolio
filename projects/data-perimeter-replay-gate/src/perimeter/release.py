"""Writes the files a release needs: Terraform to attach the policy, and the change record."""

from __future__ import annotations

import hashlib
import json
import re
from itertools import groupby
from typing import Any

from .policy import PolicyError, load_json, parse_policy
from .replay import Result, Scenario


def _controls(r: Result) -> list[tuple[str, str, str]]:
    closed = sum(not c.open for c in r.theft)
    works = sum(not c.refused for c in r.must_work)
    return [
        ("AC-3", "Access enforcement", f"{r.counts['judged']:,} logged calls evaluated against the attached policies."),
        ("AC-4", "Information flow enforcement", f"{closed} of {len(r.theft)} listed theft cases are refused."),
        ("SC-7", "Boundary protection", "The networks named in the policy with the hash above, and the same cases."),
        ("CM-4", "Impact analyses", f"Affected callers found before release: {len(r.groups)}."),
        ("CP-10", "System recovery", f"{works} of {len(r.must_work)} cases that must keep working do so."),
    ]


def _hcl(value: Any, depth: int) -> str:
    pad, end = "  " * (depth + 1), "  " * depth
    if isinstance(value, dict):
        rows = [
            (k if re.fullmatch(r"[A-Za-z_]\w*", k) else _hcl(k, 0), _hcl(v, depth + 1)) for k, v in value.items()
        ]
        # terraform fmt lines up the equals signs of neighbouring one-line values.
        lines = []
        for multiline, run_of in groupby(rows, key=lambda row: "\n" in row[1]):
            run = list(run_of)
            width = 0 if multiline else max(len(k) for k, _ in run)
            lines += [f"{pad}{k:<{width}} = {v}\n" for k, v in run]
        return "{\n" + "".join(lines) + end + "}"
    if isinstance(value, list):
        return "[\n" + "".join(f"{pad}{_hcl(v, depth + 1)},\n" for v in value) + end + "]"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False).replace("${", "$${").replace("%{", "%%{")
    return json.dumps(value)


def label(name: str) -> str:
    out = re.sub(r"\W+", "_", name, flags=re.ASCII).strip("_").lower() or "policy"
    return f"p_{out}" if out[0].isdigit() else out


def digest(s: Scenario) -> str:
    doc = parse_policy(s.policy_text, s.policy_name).document
    return hashlib.sha256(json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def terraform(s: Scenario) -> str:
    doc = parse_policy(s.policy_text, s.policy_name).document
    at = label(s.policy_name)
    return f"""# Replayed policy {digest(s)}
# To roll back, apply with -var='attach=false'. The policy stays, the attachment goes.
variable "attach" {{
  type    = bool
  default = true
}}

resource "aws_organizations_policy" "{at}" {{
  name = {_hcl(s.policy_name, 0)}
  type = "SERVICE_CONTROL_POLICY"
  content = jsonencode({_hcl(doc, 1)})
}}

resource "aws_organizations_policy_attachment" "{at}" {{
  count     = var.attach ? 1 : 0
  policy_id = aws_organizations_policy.{at}.id
  target_id = {_hcl(s.target, 0)}
}}
"""


def _cell(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text)).replace("|", "\\|")


def record(s: Scenario, r: Result) -> str:
    node = s.org.node(s.target)
    out = [
        f"# Change record: {_cell(s.policy_name)} on {_cell(node.name)}",
        "",
        f"**Decision: {'may be attached' if r.go else 'do not attach'}**",
        "",
        *(f"- {h}" for h in r.holds),
        *([""] if r.holds else []),
        f"- Policy SHA-256: `{digest(s)}` ({r.size:,} of 10,240 characters)",
        f"- Log SHA-256: `{s.log_hash}`",
        f"- Log window: {s.days} days" + (f", {r.window[0]} to {r.window[1]}" if r.window else ", no records"),
        f"- Calls replayed: {r.counts['judged']:,}. Would be refused: {r.counts['refused']:,}.",
        f"- Already failing today: {r.counts['already_failing']:,}. Outside these policies: {r.counts['exempt']:,}.",
        "",
        "## Callers",
        "",
        "| Caller | Outcome | Calls | Actions | Note |",
        "|---|---|---|---|---|",
        *(
            f"| {_cell(g.name)} | {g.status} | {g.calls} | {', '.join(g.actions)} | {_cell(g.note or g.why)} |"
            for g in r.groups
        ),
        *(["| none refused | | | | |"] if not r.groups else []),
        "",
        "## Must not work",
        "",
        "| Case | Result |",
        "|---|---|",
        *(f"| {_cell(c.name)} | {'OPEN' if c.open else _cell(c.stopped_by)} |" for c in r.theft),
        "",
        "## Must keep working",
        "",
        "| Case | Result |",
        "|---|---|",
        *(f"| {_cell(c.name)} | {'FAILS: ' + _cell(c.stopped_by) if c.refused else 'works'} |" for c in r.must_work),
        "",
        "## Evidence for NIST SP 800-53 controls",
        "",
        "| Control | Title | What this record shows |",
        "|---|---|---|",
        *(f"| {c} | {t} | {_cell(w)} |" for c, t, w in _controls(r)),
        "",
        "This record supports an assessment. It does not say that a control is met.",
        "",
        "## Watch after attaching",
        "",
        "Run this in CloudWatch Logs Insights on the organization trail. Each row is a refusal to look at.",
        "Callers with a signed refusal are left out.",
        "",
        "```",
        "fields coalesce(userIdentity.sessionContext.sessionIssuer.arn, userIdentity.arn) as caller",
        "| filter errorCode like /AccessDenied/ and errorMessage like /service control policy/",
        *(f"| filter caller != {json.dumps(g.caller)}" for g in r.groups if g.status == "accepted"),
        "| stats count() as refused, max(eventTime) as latest by caller, eventSource, eventName",
        "| sort refused desc",
        "```",
        "",
        "Roll back with `terraform apply -var='attach=false'`.",
        "",
    ]
    return "\n".join(out)


def policy_from(text: str) -> dict[str, str | None]:
    """Takes a policy document, or the output of `terraform show -json` that holds one."""
    doc = load_json(text, "The file")
    if not (isinstance(doc, dict) and "resource_changes" in doc):
        parse_policy(text, "pasted")
        return {"policy": json.dumps(doc, indent=2), "name": None, "target": None}
    changes = doc["resource_changes"] if isinstance(doc["resource_changes"], list) else []
    found, targets = [], []
    for c in changes:
        change = c.get("change") if isinstance(c, dict) else None
        after = change.get("after") if isinstance(change, dict) else None
        if not isinstance(after, dict) or change.get("actions") == ["no-op"]:
            continue
        kind = c.get("type")
        if kind == "aws_organizations_policy" and after.get("type", "SERVICE_CONTROL_POLICY") == "SERVICE_CONTROL_POLICY":
            found.append((str(c.get("address")), after))
        elif kind == "aws_organizations_policy_attachment" and after.get("target_id"):
            targets.append(str(after["target_id"]))
    if len(found) != 1:
        names = ", ".join(a for a, _ in found) or "none"
        raise PolicyError(f"The plan must change exactly one service control policy. It changes: {names}")
    after = found[0][1]
    if not isinstance(after.get("content"), str):
        raise PolicyError("The plan does not know the policy content yet, so there is nothing to replay")
    parse_policy(after["content"], "planned")
    return {
        "policy": json.dumps(json.loads(after["content"]), indent=2),
        "name": str(after.get("name") or "planned-policy"),
        "target": targets[0] if len(set(targets)) == 1 else None,
    }
