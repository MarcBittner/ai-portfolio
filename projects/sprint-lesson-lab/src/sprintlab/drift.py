"""Find lesson code that no longer matches current libraries and propose the replacement, per slide, demo-guide step and brief."""

from __future__ import annotations

import re

from .lessons import SPRINTS

RULES = [
    ("openai-chat-v0", r"openai\.ChatCompletion\.create\(", "client.chat.completions.create(", "The module-level ChatCompletion call was removed in openai 1.0; create a client once and call it.", "block"),
    ("openai-completion-v0", r"openai\.Completion\.create\(model=\"text-davinci-003\", prompt=(\w+)\)", r'client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": \1}])', "Completion models were retired; use a chat model read from configuration.", "block"),
    ("retired-model-id", r"model=\"(gpt-3\.5-turbo|claude-2|claude-instant-1)\"", "model=MODEL", "A hard-coded model id goes stale; read it from one setting (MODEL = os.environ[\"LLM_MODEL\"]) so a lesson is one line from current.", "warn"),
    ("langchain-vectorstores", r"from langchain\.vectorstores import Chroma", "from langchain_chroma import Chroma", "Integrations moved out of the core langchain package into their own packages.", "block"),
    ("langchain-legacy-chain", r"from langchain\.chains import ConversationalRetrievalChain", "from langgraph.prebuilt import create_react_agent", "Legacy chains are deprecated; teach the same step as a small agent so it matches the agents lesson.", "block"),
    ("langchain-legacy-chain", r"ConversationalRetrievalChain\.from_llm\(llm, retriever\)", "create_react_agent(llm, tools=[retriever_tool])", "The retriever becomes a tool the agent may call.", "block"),
    ("fastapi-on-event", r'@app\.on_event\("startup"\)\ndef \w+\(\):\n    (app\.state\.model = load_model\(\))', r"@asynccontextmanager\nasync def lifespan(app):\n    \1\n    yield  # pass lifespan=lifespan to FastAPI(...)", "on_event is deprecated in favour of a lifespan context manager.", "warn"),
]


def scan_code(code: str) -> tuple[str, list[dict]]:
    found, out = [], code
    for rid, pat, repl, why, sev in RULES:
        if re.search(pat, out):
            out = re.sub(pat, repl, out)
            found.append({"rule": rid, "severity": sev, "why": why})
    return out, found


def adapt(sprint_id: str) -> dict:
    sp = SPRINTS[sprint_id]
    slides, touched = [], {}
    for s in sp["slides"]:
        if not s["code"]:
            continue
        new, found = scan_code(s["code"])
        if found:
            touched[s["n"]] = True
            slides.append({"slide": s["n"], "title": s["title"], "before": s["code"], "after": new, "findings": found})
    guide = [{"step": g["step"], "slide": g["slide"], "text": g["text"], "recheck": g["slide"] in touched} for g in sp["demo_guide"]]
    n_find = sum(len(s["findings"]) for s in slides)
    blocks = sum(1 for s in slides for f in s["findings"] if f["severity"] == "block")
    return {
        "id": sprint_id, "title": sp["title"], "slides_total": len(sp["slides"]), "slides": slides, "demo_guide": guide,
        "brief": sp["brief"], "findings": n_find, "blocking": blocks,
        "verdict": "rework before the lecture" if blocks else ("tidy" if n_find else "current"),
        "rerun": [f"Re-run demo-guide step {g['step']} against current library versions" for g in guide if g["recheck"]],
    }


def facts(a: dict) -> tuple[str, str]:
    if not a["findings"]:
        t = f"{a['title']}: every code sample matches current libraries; nothing to rework."
        return t, t
    rules = ", ".join(dict.fromkeys(f["rule"] for s in a["slides"] for f in s["findings"]))
    steps = ", ".join(str(g["step"]) for g in a["demo_guide"] if g["recheck"])
    facts_ = f"{a['title']}: {a['findings']} outdated patterns on {len(a['slides'])} of {a['slides_total']} slides ({rules}); demo-guide steps to re-run: {steps}."
    template = f"{a['verdict'].capitalize()}: {a['findings']} outdated patterns on {len(a['slides'])} of {a['slides_total']} slides; re-run demo-guide steps {steps} after the edit."
    return facts_, template
