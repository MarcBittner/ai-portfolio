"""FastAPI service: channel data, verdicts, 30-day plan, budget scenario, model-drafted summary."""

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse

from growth_plan import __version__, llm
from growth_plan.analysis import channel_table, describe, plan, scenario, verdicts
from growth_plan.data import ACV, MONTHS, STAGES, generate

STATIC = Path(__file__).parent / "static"


@lru_cache(maxsize=1)
def table() -> list[dict]:
    return verdicts(channel_table(generate()))


def create_app() -> FastAPI:
    app = FastAPI(title="devtool-growth-plan-desk", version=__version__)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/channels")
    def channels():
        t = table()
        return {"stages": STAGES, "months": MONTHS, "acv": ACV, "channels": t,
                "total_won": sum(c["won"] for c in t)}

    @app.get("/api/plan")
    def get_plan():
        return {"weeks": plan(table())}

    @app.get("/api/scenario")
    def get_scenario(shift: int = 50):
        return scenario(table(), shift)

    @app.post("/api/summary")
    def summary(request: Request):
        facts = describe(table())
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        out = llm.draft_summary(facts, visitor.split(",")[0].strip())
        if out["text"] and not llm.on_topic(out["text"], facts):
            out = {**out, "text": "", "label": "The model's answer did not use the data and is not shown. " + out["label"]}
        return {"facts": facts, "model": out}

    return app


app = create_app()
