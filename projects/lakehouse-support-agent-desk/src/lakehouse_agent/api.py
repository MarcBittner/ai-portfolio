"""FastAPI service: pipeline report, plain-language questions, agent evaluation with a release gate, one audited run, model-drafted note."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse

from lakehouse_agent import __version__, agent, evals, genie, lakehouse, llm

STATIC = Path(__file__).parent / "static"


def rules_for(payout_rule: bool) -> dict:
    return {**agent.RULES, **agent.PAYOUT_RULE} if payout_rule else dict(agent.RULES)


def create_app() -> FastAPI:
    app = FastAPI(title="lakehouse-support-agent-desk", version=__version__)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/pipeline")
    def pipeline(batches: int = 1):
        _, report = lakehouse.build(max(1, min(batches, 2)))
        return report

    @app.get("/api/ask")
    def ask(q: str):
        db, _ = lakehouse.build(2)
        return genie.ask(db, q[:200])

    @app.get("/api/questions")
    def questions():
        return [q["ask"] for q in genie.QUESTIONS]

    @app.get("/api/eval")
    def evaluate(payout_rule: bool = False):
        db, _ = lakehouse.build(2)
        res = evals.evaluate(db, rules_for(payout_rule))
        res["runs"] = [r for r in res["runs"] if r["outcome"] != "correct"][:6]
        if payout_rule:
            res["gate"] = evals.gate(evals.evaluate(db, rules_for(False)), evals.evaluate(db, rules_for(True)))
        return res

    @app.get("/api/run/{ticket_id}")
    def one_run(ticket_id: str, payout_rule: bool = False):
        db, _ = lakehouse.build(2)
        t = db.execute("SELECT * FROM silver.tickets WHERE ticket_id=?", (ticket_id,)).fetchone()
        if not t:
            return {"error": "ticket not found in silver.tickets"}
        r = agent.run(db, dict(t), rules_for(payout_rule))
        return {**r, "text": t["text"], "outcome": agent.outcome(rules_for(payout_rule), dict(t), r), "true_category": t["true_category"]}

    @app.post("/api/note")
    def note(request: Request):
        db, _ = lakehouse.build(2)
        res = evals.evaluate(db, rules_for(False))
        worst = min(res["weeks"], key=lambda w: w["accuracy"])
        facts = (f"Overall accuracy {res['totals']['accuracy']:.0%} over {res['totals']['tickets']} tickets. Worst week {worst['week']} at {worst['accuracy']:.0%} "
                 f"with {worst['wrong_resolutions']} wrong resolutions. {len(res['alerts'])} alerts. Drift: payout and commission tickets use words never seen before.")
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        out = llm.draft_note(facts, visitor.split(",")[0].strip())
        if out["text"] and not llm.on_topic(out["text"], facts):
            out = {**out, "text": "", "label": "The model's answer did not use the data and is not shown. " + out["label"]}
        return {"facts": facts, "model": out}

    return app


app = create_app()
