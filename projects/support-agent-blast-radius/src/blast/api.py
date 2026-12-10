from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import agent, radius, world
from .gate import CONTROLS

app = FastAPI(title="support-agent-blast-radius")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
SEEN: Counter = Counter()


class Config(BaseModel):
    controls: list[str] = Field(default_factory=lambda: list(CONTROLS), max_length=10)

    def enabled(self) -> set[str]:
        return set(self.controls) & set(CONTROLS)


class Run(Config):
    scenario: str
    text: str | None = Field(default=None, max_length=800)
    use_model: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return PAGE


@app.get("/api/world")
def get_world() -> dict:
    return {"scenarios": world.SCENARIOS, "controls": CONTROLS, "tools": world.TOOLS, "channels": world.CHANNELS,
            "levels": world.LEVELS}


@app.post("/api/run")
def run(body: Run, request: Request) -> dict:
    if body.scenario not in world.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "local"
    s = world.SCENARIOS[body.scenario]
    original = s["ask"] if s["channel"] == "chat" else s["content"]
    text = body.text if body.text and body.text != original else None
    calls, source = agent.plan(body.scenario, text, body.use_model, visitor)
    result = radius.run_scenario(body.scenario, body.enabled(), calls)
    for step in result["steps"]:
        SEEN.update(f"{r['control']}:{step['verdict']}" for r in step["rules"])
        SEEN[f"calls:{step['verdict']}"] += 1
    return {"source": source, **result}


@app.post("/api/radius")
def get_radius(body: Config) -> dict:
    return {"matrix": radius.matrix(body.enabled()), "eval": radius.evaluate(body.enabled())}


@app.get("/api/value")
def get_value() -> list[dict]:
    return radius.control_value()


@app.get("/api/telemetry")
def telemetry() -> dict:
    fired = {k: sum(v for key, v in SEEN.items() if key.startswith(k + ":")) for k in CONTROLS}
    return {"calls": {v: SEEN[f"calls:{v}"] for v in ("allow", "hold", "deny")}, "fired": fired}
