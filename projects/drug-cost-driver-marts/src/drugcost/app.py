import threading
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import governance, pipeline

app = FastAPI(title="drug-cost-driver-marts")
lock = threading.Lock()
run = pipeline.Run()
audit: list[dict] = []
STATIC = Path(__file__).parent / "static"


class Hold(BaseModel):
    ndc: str = Field(max_length=11)
    effective_date: str = Field(max_length=10)
    reason: str = Field(min_length=5, max_length=200)


def state() -> dict:
    return {
        "published": run.published,
        "log": run.log,
        "raw_checks": run.raw_checks,
        "clean_checks": run.clean_checks,
        "holds": run.rows("select * from price_holds"),
        "claims": run.rows("select count(*) as n from claims")[0]["n"],
        "file_rows": run.rows("select count(*) as n from drug_file")[0]["n"],
    }


def need_marts() -> None:
    if not run.published:
        raise HTTPException(409, "Nothing is published yet. Run the pipeline and clear the failed check.")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def get_state():
    with lock:
        return state()


@app.post("/api/reset")
def reset():
    with lock:
        run.reset()
        audit.clear()
        return state()


@app.post("/api/run")
def run_pipeline():
    with lock:
        run.run()
        return state()


@app.post("/api/hold")
def hold(body: Hold):
    with lock:
        try:
            run.hold(body.ndc, body.effective_date, body.reason.strip())
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return state()


@app.get("/api/drivers")
def drivers():
    with lock:
        need_marts()
        rows = run.rows("select * from mart_cost_drivers order by abs(cost_q3 - cost_q2) desc")
        total = {k: sum(r[k] or 0 for r in rows) for k in ("cost_q2", "cost_q3", "price_effect", "volume_effect", "mix_effect")}
        return {"total": total, "drugs": rows, "savings": run.rows("select * from mart_savings order by quarterly_savings desc")}


@app.get("/api/fills")
def fills(drug: str, role: str = "analyst"):
    if role not in governance.ROLES:
        raise HTTPException(422, "unknown role")
    with lock:
        need_marts()
        rows = run.rows(
            "select claim_id, fill_date, member_token, member_id, member_name, birth_date, age_band, zip3, drug_name, paid_amount "
            "from fct_claim_fills where drug_name = ? and quarter = 'Q3' order by paid_amount desc, claim_id limit 8",
            [drug],
        )
        rows, hidden = governance.mask(rows, pipeline.phi_tags("fct_claim_fills"), role)
        audit.insert(0, {
            "at": datetime.now(UTC).strftime("%H:%M:%S UTC"),
            "role": governance.ROLES[role]["label"],
            "read": f"{len(rows)} fills of {drug}",
            "identifiers_shown": "member_name" not in hidden and bool(rows),
        })
        del audit[50:]
        return {"rows": rows, "hidden": hidden, "audit": audit[:8]}


@app.get("/api/extract")
def extract():
    with lock:
        need_marts()
        return run.rows("select * from mart_client_extract order by plan, therapeutic_class")


@app.get("/api/dictionary")
def dictionary():
    return [
        {"model": m["name"], "about": m["description"],
         "columns": [{"name": c["name"], "about": c["description"], "phi": c["config"]["meta"]["phi"]} for c in m["columns"]]}
        for m in pipeline.schema()["models"]
    ]
