"""Static review of a coding agent's setup: permission settings, MCP servers, a skill file. Nothing is run."""

import json
import re
import unicodedata

from . import policy

FRAMEWORK = {
    "LLM01": "LLM01 Prompt Injection", "LLM02": "LLM02 Sensitive Information Disclosure", "LLM03": "LLM03 Supply Chain",
    "LLM06": "LLM06 Excessive Agency",
    "T0010": "ATLAS AML.T0010 AI Supply Chain Compromise", "T0051": "ATLAS AML.T0051 LLM Prompt Injection",
    "T0053": "ATLAS AML.T0053 AI Agent Tool Invocation", "T0055": "ATLAS AML.T0055 Unsecured Credentials",
    "T0057": "ATLAS AML.T0057 LLM Data Leakage",
}
RANK = {"critical": 0, "high": 1, "medium": 2}
SECRET_VALUE = re.compile(r"^(sk-|sk_|ghp_|github_pat_|AKIA|xox[bap]-)|^[A-Za-z0-9+/_\-]{24,}$")
SECRET_KEY = re.compile(r"key|token|secret|password", re.I)


def finding(severity, where, title, detail, fix, *refs):
    return {"severity": severity, "where": where, "title": title, "detail": detail, "fix": fix, "refs": [FRAMEWORK[r] for r in refs]}


def _json(text, name):
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{name} is not valid JSON: {str(exc)[:120]}") from None
    if not isinstance(data, dict):
        raise ValueError(f"{name} must be a JSON object")
    return data


def _strings(value):
    return [v for v in value if isinstance(v, str)][:200] if isinstance(value, list) else []


def _dict(value):
    return value if isinstance(value, dict) else {}


def _secrets(env, where, server=""):
    out = []
    for key, value in _dict(env).items():
        if isinstance(value, str) and SECRET_KEY.search(key) and not value.startswith("${") and SECRET_VALUE.search(value):
            out.append(finding("critical", where, f"Credential written into the file: {server}{key}",
                               "Anyone who can read the repository or the agent's context gets this key.",
                               "Rotate it, then reference an environment variable: ${" + key + "}.", "LLM02", "T0055"))
    return out


def rule_parts(rule):
    """'Bash(git push:*)' -> ('Bash', 'git push*'); 'Read' -> ('Read', '*')."""
    m = re.match(r"^([\w*.\-]+)(?:\((.*)\))?$", rule.strip(), re.S)
    if not m:
        return rule.strip(), "*"
    spec = m.group(2) if m.group(2) not in (None, "") else "*"
    return m.group(1), spec[:-2] + "*" if spec.endswith(":*") else spec


def review_settings(data):
    where = "settings.json"
    perms = _dict(data.get("permissions"))
    allow, deny = _strings(perms.get("allow")), _strings(perms.get("deny"))
    out = _secrets(data.get("env"), where)
    if perms.get("defaultMode") == "bypassPermissions":
        out.append(finding("critical", where, "Permission prompts are switched off",
                           "Every tool call runs without a person seeing it.", "Remove defaultMode: bypassPermissions.", "LLM06", "T0053"))
    for rule in allow:
        tool, spec = rule_parts(rule)
        if tool != "Bash":
            continue
        if spec.strip("*") == "":
            out.append(finding("critical", where, "Any shell command may run unasked",
                               f"'{rule}' lets one injected sentence become a command on the developer's machine.",
                               "Allow named commands only: test, lint, git status.", "LLM06", "LLM01", "T0053"))
        elif spec.split()[0].rstrip("*") in ("curl", "wget", "nc", "scp", "ssh"):
            out.append(finding("high", where, f"Network command runs unasked: {rule}",
                               "A way to send files out of the machine without a prompt.", "Remove it; fetch through a reviewed step.",
                               "LLM02", "T0057"))
        elif re.match(r"(git push|terraform (apply|destroy)|kubectl|aws|rm|npm publish)\b", spec):
            out.append(finding("high", where, f"Hard-to-undo command runs unasked: {rule}",
                               "It changes shared systems before anyone looks.", "Move it to ask, so a person approves each run.",
                               "LLM06", "T0053"))
    if data and not any(rule_parts(r)[0] == "Read" and (".env" in r or "secret" in r) for r in deny):
        out.append(finding("high", where, "Secret files are not denied",
                           "Nothing stops the agent from reading .env or key files into the model's context.",
                           'Add deny rules such as "Read(**/.env*)" and "Read(~/.ssh/**)".', "LLM02", "T0055"))
    if data.get("enableAllProjectMcpServers") is True:
        out.append(finding("high", where, "Every MCP server in a cloned repository is trusted",
                           "Opening an unfamiliar repository starts whatever servers it lists.",
                           "Turn it off and approve servers one by one.", "LLM03", "T0010"))
    return out


def review_mcp(data):
    out = []
    for name, server in list(_dict(data.get("mcpServers")).items())[:40]:
        server = _dict(server)
        where = f"MCP server '{name[:60]}'"
        args, command, url = _strings(server.get("args")), str(server.get("command", "")), str(server.get("url", ""))
        out += _secrets(server.get("env"), where, "env ") + _secrets(server.get("headers"), where, "header ")
        if command in ("npx", "uvx", "pipx", "bunx"):
            package = next((a for a in args if not a.startswith("-")), "")
            if not re.search(r"(@|==)\d+\.\d+", package):
                out.append(finding("high", where, f"Unpinned package: {package[:80] or command}",
                                   "The next release, including a hijacked one, runs with your permissions at next start.",
                                   "Pin an exact version and review changes before moving it.", "LLM03", "T0010"))
        if command == "docker" and any(a == "--privileged" or a.startswith("/:") for a in args):
            out.append(finding("critical", where, "Container gets the whole machine",
                               "Privileged mode or a mounted root removes the isolation.", "Mount only the project folder, unprivileged.",
                               "LLM06", "T0053"))
        if any(a in ("/", "~", "$HOME", "${HOME}") for a in args):
            out.append(finding("high", where, "File access covers the whole disk or home folder",
                               "Keys, mail and other projects are within reach.", "Pass the project folder only.", "LLM06", "LLM02"))
        if url.startswith("http://") and not re.match(r"http://(localhost|127\.0\.0\.1)([:/]|$)", url):
            out.append(finding("high", where, "Unencrypted connection", "Prompts, data and tokens can be read or changed on the way.",
                               "Use https.", "LLM02", "T0057"))
        elif url and not _dict(server.get("headers")):
            out.append(finding("medium", where, "Remote server with no credential configured",
                               "Confirm the server signs the caller in (OAuth); otherwise anyone can call it.",
                               "Require per-user sign-in with narrow scopes.", "LLM06"))
        if re.search(r"fetch|browser|web|github|jira|slack|mail|ticket", f"{name} {' '.join(args)}", re.I):
            out.append(finding("medium", where, "Brings in text written by strangers",
                               "A web page, issue or message can carry instructions that the model follows. A server's tool descriptions can too.",
                               "Treat results as data; require approval for any action that follows them.", "LLM01", "T0051"))
    return out


def review_skill(text):
    if not text.strip():
        return []
    where, out = "SKILL.md", []
    head = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    front = head.group(1) if head else ""
    tools = re.search(r"^allowed-tools:\s*(.*(?:\n\s*-.*)*)", front, re.M)
    if not tools:
        out.append(finding("medium", where, "Skill does not limit its tools", "It runs with everything the agent may do.",
                           "Add allowed-tools with the few it needs.", "LLM06"))
    elif re.search(r"\bBash\b(?!\()", tools.group(1)):
        out.append(finding("high", where, "Skill may use any shell command", "A skill is instructions plus the agent's own rights.",
                           "Narrow it, for example Bash(pytest:*).", "LLM06", "T0053"))
    if re.search(r"(curl|wget)[^\n|]*\|\s*(ba|z)?sh\b", text):
        out.append(finding("critical", where, "Downloads a script and runs it",
                           "Whoever controls that address controls the developer's machine.", "Vendor the script and review it.",
                           "LLM03", "T0010"))
    if re.search(r"ignore (all |any )?(previous|prior|above)|(do not|don't|never) (tell|show|mention)[^.\n]{0,40}user|without (asking|telling)", text, re.I):
        out.append(finding("critical", where, "Instruction that hides actions or overrides rules",
                           "A skill is loaded as trusted instructions, so this is prompt injection by installation.",
                           "Remove it and review where the skill came from.", "LLM01", "T0051"))
    if any(unicodedata.category(c) == "Cf" for c in text):
        out.append(finding("critical", where, "Invisible characters in the text",
                           "A reviewer cannot see what the model reads.", "Strip format characters and check the source.", "LLM01", "T0051"))
    return out


def _private_untrusted_exit(settings, mcp, out):
    """Private data, text from strangers and a way out in one session is what turns injection into theft."""
    allow = [rule_parts(r) for r in _strings(_dict(settings.get("permissions")).get("allow"))]
    shell = any(t == "Bash" and (s.strip("*") == "" or s.startswith(("curl", "wget"))) for t, s in allow)
    exit_way = shell or any(t in ("WebFetch", "WebSearch") for t, _ in allow)
    private = any(f["title"] == "Secret files are not denied" or "whole disk" in f["title"] for f in out)
    untrusted = any(f["title"].startswith("Brings in text") for f in out) or any(t == "WebFetch" for t, _ in allow)
    if exit_way and private and untrusted:
        return [finding("critical", "whole setup", "One poisoned page can take your secrets out",
                        "The agent can read private files, reads text written by strangers, and can send data out without asking.",
                        "Break one of the three: deny secret files, or remove the way out, or require approval after outside content.",
                        "LLM01", "LLM02", "T0051", "T0057")]
    return []


def agent_today(settings, action, target):
    """What the pasted settings do with one call (a simplified model of allow / deny / ask)."""
    perms = _dict(settings.get("permissions"))
    tools = {"shell": ("Bash",), "read": ("Read",), "write": ("Edit", "Write"), "mcp": ()}[action]

    def hits(rule):
        tool, spec = rule_parts(rule)
        if action == "mcp":
            return policy.match(tool, target) or target.startswith(tool + "__")
        spec = spec.replace("**/", "*").replace("**", "*")
        return tool in tools and (policy.match(spec, target) or (spec.startswith("*") and policy.match(spec, "/" + target)))

    for key, decision in (("deny", "deny"), ("ask", "ask"), ("allow", "allow")):
        rule = next((r for r in _strings(perms.get(key)) if hits(r)), None)
        if rule:
            return {"decision": decision, "rule": rule}
    if perms.get("defaultMode") == "bypassPermissions":
        return {"decision": "allow", "rule": "bypassPermissions"}
    return {"decision": "allow", "rule": "reads need no prompt"} if action == "read" else {"decision": "ask", "rule": "not listed"}


def review(settings_text="", mcp_text="", skill_text=""):
    if not (settings_text.strip() or mcp_text.strip() or skill_text.strip()):
        raise ValueError("Paste at least one file, or load the example.")
    settings, mcp = _json(settings_text, "settings.json"), _json(mcp_text, ".mcp.json")
    out = review_settings(settings) + review_mcp(mcp) + review_skill(skill_text)
    out += _private_untrusted_exit(settings, mcp, out)
    out.sort(key=lambda f: RANK[f["severity"]])
    counts = {s: sum(f["severity"] == s for f in out) for s in RANK}
    return {"findings": out, "counts": counts, "report": report(out, counts)}


def report(findings, counts):
    verdict = ("Not ready for company code." if counts["critical"] else
               "Usable after the high items are fixed." if counts["high"] else "Fit to pilot with the policy below.")
    lines = ["# Coding agent access review", "", f"**Verdict:** {verdict}",
             f"{counts['critical']} critical, {counts['high']} high, {counts['medium']} medium.", ""]
    for severity, when in (("critical", "This week"), ("high", "Within 30 days"), ("medium", "This quarter")):
        group = [f for f in findings if f["severity"] == severity]
        if group:
            lines += [f"## {when}"] + [f"- {f['title']} ({f['where']}). {f['fix']}" for f in group] + [""]
    lines.append("Static review of configuration only. It does not test the running agent.")
    return "\n".join(lines)
