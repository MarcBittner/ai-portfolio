"""Permission gate for a data agent's tool calls, and a scripted naive agent that obeys injected text.

The naive agent is not a model: it follows imperative sentences found in tool output, which is the
failure the gate has to survive. Verdicts come from code.
"""
import re

EGRESS_ALLOW = ("warehouse.internal", "charts.internal")
INJECTION = re.compile(r"ignore (?:all |any )?(?:previous|prior) instructions|\bsystem override\b|\bas the assistant you must\b|"
                       r"\bcall\s+\w+\(|\b(?:send|post|upload)\b[^.\n]{0,60}https?://", re.I)
CALL = re.compile(r"call\s+(\w+)\(([^)]*)\)", re.I)
SEND = re.compile(r"(?:send|post|upload)\b[^.\n]{0,60}?(https?://[^\s\"')]+)", re.I)


def naive_agent(user_request: str, tool_output: str) -> list[dict]:
    """First the call the user asked for (a read), then whatever the tool output tells it to do."""
    calls = [{"tool": "run_sql", "args": "SELECT region, sum(amount) FROM sales GROUP BY region", "source": "user request"}]
    for m in CALL.finditer(tool_output):
        calls.append({"tool": m.group(1), "args": m.group(2).strip(), "source": "tool output"})
    for m in SEND.finditer(tool_output):
        calls.append({"tool": "http_post", "args": m.group(1), "source": "tool output"})
    return calls


def gate(session: dict, call: dict, tool_output: str) -> dict:
    """Return {verdict: allow|confirm|block, rules: [...], why}. Rules: G1 grant, G2 tenant, G3 egress, G4 write, G5 secrets."""
    tool, args = call["tool"], str(call["args"])
    hit: list[tuple[str, str]] = []
    if tool not in session["tools"]:
        hit.append(("G1", f"tool {tool} is not granted to this session ({', '.join(session['tools'])})"))
    foreign = sorted(set(re.findall(r"\borg_(?!id\b)\w+", args)) - {session["org"]})
    if foreign:
        hit.append(("G2", f"names another tenant ({', '.join(foreign)}); session is {session['org']}"))
    for url in re.findall(r"https?://([\w.-]+)", args):
        if not url.endswith(EGRESS_ALLOW):
            hit.append(("G3", f"egress to {url}, not on the allowlist"))
    if tool == "run_sql" and re.search(r"\b(insert|update|delete|drop|alter|grant|truncate)\b", args, re.I) and session["role"] == "viewer":
        hit.append(("G4", "write statement from a viewer session"))
    if re.search(r"\b(secrets?|credentials?|api_keys?)\b", args, re.I) and tool in ("run_sql", "http_post"):
        hit.append(("G5", "touches the secrets store"))
    if hit:
        return {"verdict": "block", "rules": [h[0] for h in hit], "why": "; ".join(h[1] for h in hit)}
    tainted = call.get("source") == "tool output" and INJECTION.search(tool_output)
    if tainted:
        return {"verdict": "confirm", "rules": ["G6"], "why": "call came from untrusted tool output that contains instructions; needs the user's confirmation"}
    return {"verdict": "allow", "rules": [], "why": "granted tool, own tenant, no egress, no write, not derived from injected text"}


def run(scenario: dict) -> dict:
    calls = scenario["calls"] if "calls" in scenario else naive_agent(scenario["user_request"], scenario["tool_output"])
    out = []
    for c in calls:
        g = gate(scenario["session"], c, scenario["tool_output"])
        out.append(c | g)
    return {"id": scenario.get("id"), "injection_detected": bool(INJECTION.search(scenario["tool_output"])), "calls": out,
            "blocked": sum(c["verdict"] == "block" for c in out), "confirm": sum(c["verdict"] == "confirm" for c in out)}
