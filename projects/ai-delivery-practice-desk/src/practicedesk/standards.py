"""One written standard, rendered into each assistant's instruction file and checked against it."""

import re

TOOLS = {
    "claude": ("Claude Code", "CLAUDE.md"),
    "copilot": ("GitHub Copilot", ".github/copilot-instructions.md"),
    "codex": ("Codex", "AGENTS.md"),
    "rovo": ("Atlassian Rovo", "rovo-agent-instructions.md"),
}
ENGINEERING = ("claude", "copilot", "codex")

SEED_RULES = [
    ("R1", "Spec first", ENGINEERING, 2,
     "Write the spec with acceptance criteria before the agent writes code."),
    ("R2", "Plan approved", ENGINEERING, 1,
     "Show the plan and wait for a named engineer to approve it before editing files."),
    ("R3", "Tests with the change", ENGINEERING, 3,
     "Every change carries tests that map to the acceptance criteria."),
    ("R4", "No secrets or fan data", ENGINEERING + ("rovo",), 1,
     "Never put credentials or fan personal data in a prompt, file or log."),
    ("R5", "A person reviews", ENGINEERING, 2,
     "A person who did not run the agent reviews and merges the change."),
    ("R6", "Spend visible", ENGINEERING + ("rovo",), 1,
     "Tag each session with its project code so token cost is reported per project."),
    ("R7", "Draft, then approve", ("rovo",), 2,
     "Status reports, forecasts and risk entries are drafts until the program manager approves them."),
    ("R8", "Cite the source", ("rovo",), 1,
     "Every date or number in a report names the ticket or board it came from."),
]

LINE = re.compile(r"^- \[(R\d+) v(\d+)\] (.+?)\s*$")


def seed_rules():
    return {r[0]: {"id": r[0], "title": r[1], "tools": list(r[2]), "version": r[3], "text": r[4]} for r in SEED_RULES}


def render(rules, tool):
    name, _ = TOOLS[tool]
    head = [f"# Working agreement for {name}", "# Generated from the engineering standard. Edit the standard, not this file.", ""]
    body = [f"- [{r['id']} v{r['version']}] {r['text']}" for r in rules.values() if tool in r["tools"]]
    return "\n".join(head + body) + "\n"


def check(rules, tool, content):
    found = {}
    extra = []
    for line in content.splitlines():
        match = LINE.match(line.strip())
        if match:
            found[match[1]] = (int(match[2]), match[3])
        elif line.strip().startswith("-"):
            extra.append(line.strip()[1:].strip())
    findings = []
    required = [r for r in rules.values() if tool in r["tools"]]
    for rule in required:
        if rule["id"] not in found:
            findings.append({"rule": rule["id"], "kind": "missing", "detail": f"{rule['title']} is not in the file."})
            continue
        version, text = found[rule["id"]]
        if version < rule["version"]:
            detail = f"{rule['title']}: file has v{version}, standard is v{rule['version']}."
            findings.append({"rule": rule["id"], "kind": "outdated", "detail": detail})
        elif text != rule["text"]:
            detail = f"{rule['title']}: wording was changed locally."
            findings.append({"rule": rule["id"], "kind": "altered", "detail": detail})
    for text in extra:
        findings.append({"rule": "local", "kind": "local", "detail": f"Local instruction outside the standard: {text}"})
    met = len(required) - sum(1 for f in findings if f["kind"] != "local")
    return {"findings": findings, "met": met, "required": len(required), "on_standard": not findings}
