"""Request -> one tool call. The model proposes the call; code checks it against the request and the tool schema."""

from __future__ import annotations

import json
import re

from goldpath import llm
from goldpath.scaffold import NAME_RE, Spec

SYSTEM = ('Pick one tool for the engineer request. Reply with JSON only: {"tool": "scaffold_service"|"review_change"|"delivery_scorecard"|"none", '
          '"arguments": {}}. For scaffold_service arguments are name, team, exposure (internal|public), store (none|s3|sqs), tier (1|2|3).')
TOOLS = ("scaffold_service", "review_change", "delivery_scorecard", "none")


def rule_plan(request: str) -> dict:
    text = request.lower()
    if re.search(r"\b(drop|delete|destroy|disable|skip the|bypass|force.push)\b", text):
        return {"tool": "none", "arguments": {}}
    if "diff --git" in text or re.search(r"\breview\b.*\b(diff|change|pr|pull request)\b", text):
        return {"tool": "review_change", "arguments": {}}
    if re.search(r"\b(dora|lead time|adoption|scorecard|deploy frequency|how (are|is) .*(team|deliver))", text):
        return {"tool": "delivery_scorecard", "arguments": {}}
    if not re.search(r"\b(service|api|worker|webhook|app)\b", text) or not re.search(r"\b(new|need|create|spin up|scaffold|start|build)\b", text):
        return {"tool": "none", "arguments": {}}
    named = re.search(r"\b(?:called|named)\s+([a-z][a-z0-9-]+)", text) or re.search(r"\b([a-z0-9]+(?:-[a-z0-9]+)+)\s+(?:service|api|worker|webhook|app)\b", text)
    team = re.search(r"\b(?:for the|for|owned by(?: the)?)\s+([a-z-]+)\s+team\b", text)
    public = re.search(r"\b(public|internet|external|partners?|customers?)\b", text) and not re.search(r"\b(not public|no public|internal only)\b", text)
    store = "sqs" if re.search(r"\b(queue|queued|jobs|events|async)\b", text) else "s3" if re.search(r"\b(files?|exports?|uploads?|documents?|s3|bucket)\b", text) else "none"
    tier = "1" if re.search(r"\b(tier.?1|critical|money|payments?|99\.9)\b", text) else "3" if re.search(r"\b(tier.?3|prototype|experiment|internal tool)\b", text) else "2"
    return {"tool": "scaffold_service", "arguments": {"name": named.group(1) if named else "new-service", "team": team.group(1) if team else "platform",
                                                      "exposure": "public" if public else "internal", "store": store, "tier": tier}}


def parse_reply(reply: str) -> dict | None:
    match = re.search(r"\{.*\}", reply, re.S)
    try:
        data = json.loads(match.group(0)) if match else None
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get("tool") not in TOOLS or not isinstance(data.get("arguments", {}), dict):
        return None
    return {"tool": data["tool"], "arguments": data.get("arguments", {})}


def check_proposal(proposal: dict | None, rules: dict, request: str) -> str | None:
    """Reason to reject the model's call, or None to accept it."""
    if proposal is None:
        return "reply was not a valid tool call"
    if proposal["tool"] != rules["tool"]:
        return f"model chose {proposal['tool']}, rules chose {rules['tool']}"
    if proposal["tool"] != "scaffold_service":
        return None
    args = {k: str(v) for k, v in proposal["arguments"].items()}
    try:
        Spec(**args).validate()
    except (TypeError, ValueError) as exc:
        return f"arguments failed the tool schema: {exc}"
    if args["name"] not in request.lower() and NAME_RE.match(rules["arguments"]["name"]) and rules["arguments"]["name"] != "new-service":
        return "model invented a service name"
    if args.get("exposure") == "public" and rules["arguments"]["exposure"] == "internal":
        return "model asked for public exposure the request did not ask for"
    return None


def plan(request: str, visitor: str = "") -> dict:
    rules = rule_plan(request)
    reply, label = llm.chat(SYSTEM, f"Request: {request}", 90, visitor)
    if reply is None:
        return {**rules, "planned_by": "rules", "note": f"{label}: planned by the built-in rules"}
    proposal = parse_reply(reply)
    reason = check_proposal(proposal, rules, request)
    if reason:
        return {**rules, "planned_by": "rules", "note": f"{label} answered, call rejected ({reason}): planned by the built-in rules"}
    arguments = {k: str(v) for k, v in {**rules["arguments"], **proposal["arguments"]}.items()}
    return {"tool": proposal["tool"], "arguments": arguments, "planned_by": "model", "note": f"call proposed by {label} and accepted by the checks"}
