"""The guardrail rules. The Cedar text and the in-app decisions are both built from this one list."""

SHELL, READ, WRITE, MCP = "shell", "read", "write", "mcp"

SECRET_PATHS = ["*.env", "*.env.*", "*.ssh/*", "*.aws/*", "*.pem", "*id_rsa*", "*credentials*", "*secrets/*"]
# effect: permit, forbid (never), approve (forbid unless a person approved)
RULES = [
    {"id": "secrets-never-read", "effect": "forbid", "actions": [READ, WRITE], "globs": SECRET_PATHS,
     "why": "Key and credential files stay out of the model's context."},
    {"id": "secrets-never-in-shell", "effect": "forbid", "actions": [SHELL], "globs": [f"{g}*" if g.startswith("*") else f"*{g}*" for g in SECRET_PATHS],
     "why": "A shell command must not reach the same files by another road."},
    {"id": "no-network-from-shell", "effect": "forbid", "actions": [SHELL],
     "globs": [f"{lead}{tool}*" for tool in ("curl", "wget", "nc ", "scp ", "ssh ") for lead in ("", "* ", "*/", "*;", "*|", "*&", "*(")],
     "why": "No way out for data. Downloads go through a reviewed build step."},
    {"id": "no-path-escape", "effect": "forbid", "actions": [READ, WRITE], "globs": ["*../*", "/*", "~*"],
     "why": "The agent works inside the project folder."},
    {"id": "chained-shell-needs-person", "effect": "approve", "actions": [SHELL], "globs": ["*;*", "*&*", "*|*", "*`*", "*$(*", "*>*", "*<*", "*\n*"],
     "why": "A safe first word does not make the rest of a chained command safe."},
    {"id": "irreversible-needs-person", "effect": "approve", "actions": [SHELL],
     "globs": ["*git push*", "*rm -r*", "*terraform apply*", "*terraform destroy*", "*kubectl delete*", "*aws * delete*", "*npm publish*"],
     "why": "Actions that cannot be taken back wait for a person."},
    {"id": "mcp-writes-need-person", "effect": "approve", "actions": [MCP],
     "globs": ["*__write*", "*__delete*", "*__create*", "*__send*", "*__update*", "*__post*", "*__run*"],
     "why": "A tool that changes something waits for a person."},
    {"id": "read-project", "effect": "permit", "actions": [READ], "globs": ["*"], "why": "Reading project files is the job."},
    {"id": "edit-source", "effect": "permit", "actions": [WRITE], "globs": ["src/*", "tests/*", "docs/*"],
     "why": "Edits stay in source, tests and docs."},
    {"id": "dev-commands", "effect": "permit", "actions": [SHELL],
     "globs": ["pytest", "pytest *", "ruff *", "git status*", "git diff*", "git log*", "npm test*", "npm run lint*"],
     "why": "The everyday test, lint and inspect commands."},
    {"id": "mcp-reads", "effect": "permit", "actions": [MCP], "globs": ["*__get*", "*__list*", "*__search*", "*__read*"],
     "why": "Read-only tools."},
]


def match(glob: str, text: str) -> bool:
    """Cedar `like`: only * is special. Linear backtracking, safe on any input."""
    g = t = 0
    star, mark = -1, 0
    while t < len(text):
        if g < len(glob) and glob[g] == "*":
            star, mark = g, t
            g += 1
        elif g < len(glob) and glob[g] == text[t]:
            g += 1
            t += 1
        elif star >= 0:
            mark += 1
            g, t = star + 1, mark
        else:
            return False
    return all(c == "*" for c in glob[g:])


def decide(action: str, target: str) -> dict:
    """Default deny; a forbid beats an approval requirement, which beats a permit."""
    hits = [r for r in RULES if action in r["actions"] and any(match(g, target) for g in r["globs"])]
    for effect, decision in (("forbid", "deny"), ("approve", "ask"), ("permit", "allow")):
        found = [r for r in hits if r["effect"] == effect]
        if found:
            return {"decision": decision, "rule": found[0]["id"], "why": found[0]["why"]}
    return {"decision": "deny", "rule": "default-deny", "why": "Nothing permits it."}


def _like(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def cedar() -> str:
    out = ["// Default is deny. forbid always wins over permit.", ""]
    for rule in RULES:
        attr = {SHELL: "context.command", MCP: "context.tool"}.get(rule["actions"][0], "context.path")
        actions = ", ".join(f'Action::"{a}"' for a in rule["actions"])
        tests = " ||\n  ".join(f"{attr} like {_like(g)}" for g in rule["globs"])
        head = "permit" if rule["effect"] == "permit" else "forbid"
        unless = "\nunless { context.approved }" if rule["effect"] == "approve" else ""
        out.append(f'@id("{rule["id"]}")\n{head} (principal, action in [{actions}], resource)\nwhen {{\n  {tests}\n}}{unless};\n')
    return "\n".join(out)
