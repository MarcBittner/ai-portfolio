from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from toil import agent, gateway, policy
from toil.cases import BY_ID, CASES
from toil.evaluate import evaluate

app = FastAPI(title="Platform toil agent")
PAGE = Path(__file__).parent / "static" / "index.html"


class Start(BaseModel):
    case: str
    use_model: bool = False


class Decision(BaseModel):
    action: int
    approve: bool
    approver: str = Field("you", min_length=1, max_length=40)


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": gateway.configured()}


@app.get("/api/cases")
def cases():
    return [{"id": c.id, "title": c.title, "kind": c.kind, "alert": c.alert} for c in CASES]


@app.post("/api/runs")
def start(body: Start, request: Request):
    case = BY_ID.get(body.case)
    if not case:
        raise HTTPException(404, "unknown case")
    visitor = request.headers.get("x-forwarded-for", "local").split(",")[0].strip()
    return agent.run(case, visitor, body.use_model)


@app.post("/api/runs/{run_id}/decide")
def decide(run_id: str, body: Decision):
    try:
        return agent.decide(run_id, body.action, body.approve, body.approver)
    except KeyError:
        raise HTTPException(404, "unknown run; start it again") from None
    except IndexError:
        raise HTTPException(404, "unknown action") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/unsafe/{name}")
def unsafe(name: str):
    if name not in policy.ROGUE:
        raise HTTPException(404, "unknown action")
    return policy.check(policy.ROGUE[name])


@app.get("/api/unsafe")
def unsafe_list():
    return list(policy.ROGUE)


@app.get("/api/tools")
def tools():
    return [{"tool": k, "credential": c, "writes": w} for k, (c, w) in policy.TOOLS.items()]


@app.get("/api/eval")
def eval_report():
    return evaluate()


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    t = agent.TOTALS
    lines = [f"toil_agent_runs_total {t['runs']}", f"toil_agent_tokens_estimated_total {t['tokens']}",
             f'toil_agent_prompt_info{{version="{agent.PROMPT_VERSION}"}} 1']
    lines += [f'toil_agent_actions_total{{verdict="{v.replace(" ", "_")}"}} {t[v]}' for v in ("auto", "needs approval", "blocked", "handed over")]
    return "\n".join(lines) + "\n"
