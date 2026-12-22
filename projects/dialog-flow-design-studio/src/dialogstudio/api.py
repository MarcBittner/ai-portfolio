from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .agent import compile_prompt, new_state, render, step
from .design import INTENTS, JOURNEYS, PERSONAS, SLOTS, VERSIONS
from .nlu import evaluate
from .testing import run_suite

app = FastAPI(title="Dialog flow design studio")
PAGE = (Path(__file__).parent / "page.html").read_text()

Persona = Literal["nova", "rex"]
Version = Literal["v1", "v2"]
Channel = Literal["voice", "chat", "sms"]


class Conversation(BaseModel):
    turns: list[str] = Field(max_length=30)
    persona: Persona = "nova"
    version: Version = "v2"
    channel: Channel = "chat"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE


@app.get("/api/design")
def design():
    return {
        "intents": [{"name": n, "goal": s["goal"], "examples": s["train"][:3], "asks": [SLOTS[x]["ask"] for x in JOURNEYS[n]["slots"]],
                     "action": JOURNEYS[n]["action"], "queue": JOURNEYS[n]["queue"], "changes_account": JOURNEYS[n]["writes"]} for n, s in INTENTS.items()],
        "personas": PERSONAS,
        "versions": VERSIONS,
    }


@app.post("/api/converse")
def converse(body: Conversation):
    # Stateless: the whole conversation is replayed, so the free container keeps no sessions.
    state, transcript = new_state(), []
    for turn in body.turns:
        result = step(state, turn[:300], body.persona, body.version, body.channel)
        transcript.append({"customer": turn[:300], "agent": render(body.channel, result["say"], result["buttons"]), "ranking": result["ranking"]})
    return {"greeting": PERSONAS[body.persona]["greet"], "transcript": transcript, "intent": state["intent"], "slots": state["slots"], "done": state["done"], "handoff": state["handoff"]}


@app.get("/api/prompt", response_class=PlainTextResponse)
def prompt(persona: Persona = "nova", version: Version = "v2"):
    return compile_prompt(persona, version)


@app.get("/api/tests")
def tests(version: Version = "v1"):
    return run_suite(version)


@app.get("/api/nlu")
def nlu():
    return evaluate()


@app.get("/api/design.md", response_class=PlainTextResponse)
def workshop_handout():
    lines = ["# Conversation design: home energy support", ""]
    for n, s in INTENTS.items():
        j = JOURNEYS[n]
        lines += [f"## {s['goal']} ({n})", f"Customers say: {'; '.join(s['train'][:3])}",
                  "Steps: " + " -> ".join([SLOTS[x]["ask"] for x in j["slots"]] + (["read back and confirm"] if j["writes"] else []) + [j["action"]]),
                  f"Handoff queue: {j['queue']}", ""]
    return "\n".join(lines)
