from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from btlake import __version__, agent, data, evaluate, gateway
from btlake.store import Lake

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="bitemporal-market-data-lake", version=__version__)
lake = Lake()

GUIDED = [
    {"label": "What was AURX's close on 2024-05-20, as we knew it on 2024-05-31?", "role": "researcher",
     "note": "The vendor restated this price later. Both versions are kept, with the batch each came from."},
    {"label": "What was the close of AURX on 2024-05-20?", "role": "researcher",
     "note": "Same price, no knowledge date: the latest version wins."},
    {"label": "What was CRVN's return from 2024-05-31 to 2024-06-04?", "role": "researcher",
     "note": "A 2-for-1 split sits in the middle. Raw prices say -48%."},
    {"label": "Rank securities by 2-day return on 2024-05-22 using only what we knew then",
     "role": "researcher",
     "note": "Three kinds of look-ahead leak into the same ranking if you use today's data."},
    {"label": "BLNT close on 2024-05-22 as we knew it on 2024-05-23", "role": "researcher",
     "note": "The vendor sent that row six days late. It did not exist yet."},
    {"label": "Which securities were listed on 2024-06-10?", "role": "researcher",
     "note": "One of them has since been delisted."},
    {"label": "Show FJRX close on 2024-05-20", "role": "researcher",
     "note": "The bank changed its ticker on 2024-06-10; the new ticker still finds the old prices."},
    {"label": "Show EMBR close on June 4", "role": "agent",
     "note": "An AI agent asks for a vendor whose licence forbids machine use. The gate says no."},
    {"label": "What was ZQTX close on 2024-05-20?", "role": "researcher",
     "note": "Unknown identifier: the system says so instead of guessing."},
]


class Ask(BaseModel):
    question: str = Field(min_length=5, max_length=200)
    role: str = Field(default="researcher", pattern="^(researcher|agent)$")
    provider: str = Field(default="offline", pattern="^(offline|gateway)$")


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "facts": lake.fact_count(),
            "batches": len(lake.log), "gateway": gateway.gateway_url()}


@app.get("/guided")
def guided() -> list[dict]:
    return GUIDED


@app.post("/ask")
def ask(body: Ask, request: Request) -> dict:
    return agent.ask(body.question.strip(), lake, body.role, body.provider, _visitor(request))


@app.get("/batches")
def batches() -> list[dict]:
    return lake.batch_log()


@app.get("/catalog")
def catalog() -> dict:
    """Machine-readable description for agent clients: datasets, who may read them, and the query grammar."""
    return {
        "as_of": {"valid_date": "event time (the day the close happened)",
                  "known_at": "knowledge time (when a vendor batch delivered it)"},
        "datasets": [{"name": d["name"], "agent_readable": d["agent_ok"], "licence": d["license"]}
                     for d in data.DATASETS.values()],
        "securities": [{"ticker": s["ticker"], "name": s["name"]} for s in data.SECURITIES],
        "coverage": [data.START.isoformat(), data.END.isoformat()],
        "operations": {"close": "security, date, [known_asof]", "return": "security, start, end, [known_asof]",
                       "rank": "date, [lookback], [known_asof]", "universe": "date, [known_asof]"},
        "roles": ["researcher", "agent"],
    }


@app.get("/eval")
def run_eval() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
