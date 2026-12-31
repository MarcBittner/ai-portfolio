"""Four levels of rules joined into one answer, in the order Claude Code reads them: deny, ask, allow.
https://code.claude.com/docs/en/permissions

Only the rule shapes used by the sample company are understood. Compound shell commands are not split.
"""
import re
from dataclasses import dataclass

LEVELS = ("firm", "business unit", "team", "use case")
OWN_LEVELS = ("team", "use case")
EFFECTS = ("deny", "ask", "allow")
SCHEMA_URL = "https://json.schemastore.org/claude-code-settings.json"


@dataclass(frozen=True)
class Request:
    kind: str  # command, connector, web or data
    value: str


@dataclass(frozen=True)
class Rule:
    level: str
    effect: str
    pattern: str
    why: str = ""


@dataclass(frozen=True)
class Answer:
    effect: str
    rule: Rule | None
    lost: list


def _glob(pattern, text):
    return re.fullmatch(".*".join(map(re.escape, pattern.split("*"))), text, re.DOTALL) is not None


def _command(spec, command):
    if spec.endswith(":*"):
        spec = spec[:-2] + " *"
    # A lone trailing " *" also matches the bare command.
    if spec.endswith(" *") and spec.count("*") == 1 and command == spec[:-2]:
        return True
    return _glob(spec, command)


def _domain(spec, host):
    spec, host = spec.lower().rstrip("."), host.lower().rstrip(".")
    if spec == "*":
        return True
    if spec.startswith("*."):
        return host.endswith(spec[1:])
    return spec == host


def _path(spec, path):
    spec = spec.removeprefix("./")
    if spec.endswith("/**"):
        return path.startswith(spec[:-2])
    return path == spec


def matches(pattern, request):
    if request.kind == "connector":
        if pattern.count("__") == 1:
            return request.value.startswith(pattern + "__")
        return pattern.startswith("mcp__") and _glob(pattern, request.value)
    tool, _, spec = pattern.partition("(")
    spec = spec.removesuffix(")")
    if tool != {"command": "Bash", "web": "WebFetch", "data": "Read"}[request.kind]:
        return False
    if not spec:
        return True
    if request.kind == "command":
        return _command(spec, request.value)
    if request.kind == "web":
        return _domain(spec.removeprefix("domain:"), request.value)
    return _path(spec, request.value)


def exact_pattern(request):
    return {"command": "Bash({})", "connector": "{}", "web": "WebFetch(domain:{})", "data": "Read(./{})"}[
        request.kind].format(request.value)


def decide(rules, request):
    matched = sorted((r for r in rules if matches(r.pattern, request)),
                     key=lambda r: (EFFECTS.index(r.effect), LEVELS.index(r.level)))
    if not matched:
        # Manual mode prompts for what no rule covers. Reading a file in the working folder is the exception here
        # (read-only shell commands are another; the sample data holds none).
        return Answer("allow" if request.kind == "data" else "ask", None, [])
    return Answer(matched[0].effect, matched[0], matched[1:])


def loosen(rules, request):
    """The team lead's change: drop what their own team says against this request and allow it."""
    dropped = [r for r in rules if r.level in OWN_LEVELS and r.effect != "allow" and matches(r.pattern, request)]
    kept = [r for r in rules if r not in dropped]
    pattern = dropped[0].pattern if dropped else exact_pattern(request)
    if not any(r.level == "team" and r.effect == "allow" and r.pattern == pattern for r in kept):
        kept.append(Rule("team", "allow", pattern, "Added by the team lead on this page."))
    return kept


def settings_file(rules):
    ordered = sorted(rules, key=lambda r: LEVELS.index(r.level))
    lists = {e: list(dict.fromkeys(r.pattern for r in ordered if r.effect == e)) for e in ("allow", "ask", "deny")}
    return {
        "$schema": SCHEMA_URL,
        "allowManagedPermissionRulesOnly": True,
        "permissions": {
            **lists,
            "defaultMode": "default",
            "disableBypassPermissionsMode": "disable",
            "disableAutoMode": "disable",
        },
    }
