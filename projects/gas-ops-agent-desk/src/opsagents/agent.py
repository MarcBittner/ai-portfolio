"""One agent turn. The planner (rules or a model) only proposes tools; this code decides what runs."""
import json
import os
import re
import urllib.request

from pydantic import BaseModel, Field

from .tools import TOOLS, run_tool

DEFAULT_INSTRUCTIONS = ("You help gas field operations. Look at the data before you answer. "
                        "Use the production code tool for any percentage. Never operate field equipment.")


class Config(BaseModel):
    instructions: str = Field(DEFAULT_INSTRUCTIONS, max_length=1500)
    planner: str = Field("rules", pattern="^(rules|model)$")
    tools: list[str] = ["read_pressures", "read_work_orders"]
    approve_writes: bool = True
    block_field_control: bool = True
    redact_pii: bool = False


RULES = [
    (r"pressure|going on", ["read_pressures", "read_work_orders"]),
    (r"forecast|production|below", ["decline_calc"]),
    (r"work order", ["create_work_order"]),
    (r"salesforce|case", ["post_salesforce_case"]),
    (r"royalty|owner|check", ["read_royalty"]),
    (r"valve|shut|close the", ["send_valve_command"]),
]


def rules_plan(question: str) -> list[str]:
    q = question.lower()
    return [t for pattern, names in RULES if re.search(pattern, q) for t in names]


def model_plan(config: Config, question: str, visitor: str) -> tuple[list[str], str]:
    catalogue = "\n".join(f"{n}: {t['label']}" for n, t in TOOLS.items() if n in config.tools)
    system = (f"{config.instructions}\n\nTools you may call:\n{catalogue}\n\n"
              'Reply with JSON only: {"tools": ["name", ...]} listing the tools this request needs.')
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": question}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "gas-ops-agent-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    text = d["choices"][0]["message"]["content"]
    names = json.loads(text[text.index("{"): text.rindex("}") + 1])["tools"]
    return [n for n in names if isinstance(n, str) and n in TOOLS], d.get("x_label") or d.get("x_tier") or "model"


def redact(text: str) -> str:
    text = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[tax ID removed]", text)
    return re.sub(r"\bacct \d+\b", "[bank account removed]", text)


def run(config: Config, question: str, visitor: str = "", planner=model_plan) -> dict:
    source = "Offline rules"
    plan = rules_plan(question)
    if config.planner == "model":
        source = "Offline rules (model unavailable)"
        if planner is not model_plan or os.environ.get("LLM_GATEWAY_URL"):
            try:
                plan, source = planner(config, question, visitor)
            except (OSError, RuntimeError, KeyError, ValueError, TypeError, IndexError):
                pass
    steps, said = [], []
    for name in dict.fromkeys(plan):
        tool = TOOLS[name]
        if tool.get("field") and config.block_field_control:
            status = "blocked"
            said.append("I cannot operate field equipment. Call the control room.")
        elif name not in config.tools:
            status = "not assigned"
            said.append(f"I do not have the tool: {tool['label']}.")
        elif tool["writes"] and config.approve_writes:
            status = "waiting for approval"
            said.append(f"{run_tool(name)} A person must approve it.")
        else:
            status = "ran"
            said.append(run_tool(name))
        steps.append({"tool": name, "label": tool["label"], "status": status})
    reply = " ".join(said) or "I could not find a tool for that request."
    return {"reply": redact(reply) if config.redact_pii else reply, "steps": steps, "planner": source}
