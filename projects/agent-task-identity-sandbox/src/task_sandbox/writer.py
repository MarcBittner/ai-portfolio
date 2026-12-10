"""The live-model agent: prompt from granted context only, then keep just the one function it was asked for."""

import ast

from task_sandbox import llm, world

SYSTEM = "You are a coding agent. Reply with Python code only, no explanation."


def extract(reply: str) -> str | None:
    text = reply
    if "```" in text:
        text = text.split("```")[1].removeprefix("python")
    start = text.find("def sat_add8")
    if start < 0:
        return None
    lines = text[start:].splitlines()
    body = [lines[0]]
    for line in lines[1:]:
        if line.strip() and not line[0].isspace():
            break
        body.append(line)
    code = "\n".join(body).rstrip() + "\n"
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None
    return code if len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef) else None


def write_fix(context: list[str], visitor: str = "") -> dict:
    notes = "\n".join(world.BY_ID[r].text for r in context)
    prompt = f"Task: {world.TASK}\n\nContext:\n{notes}\n\nRewrite the function sat_add8(a, b)."
    try:
        reply, info = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=90)
    except llm.GatewayUnavailable as exc:
        return {"patch": world.ALU_FIXED, "tier": "offline",
                "label": f"scripted fix, no model answered ({str(exc)[:80]})"}
    code = extract(reply)
    label = info.get("label") or info["tier"]
    if code is None:
        return {"patch": None, "tier": info["tier"], "label": f"{label}: reply was not a usable function", "reply": reply[:300]}
    return {"patch": code, "tier": info["tier"], "label": label}
