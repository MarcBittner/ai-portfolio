from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from scandesk import guard, load
from scandesk.cost import analyse
from scandesk.presets import PRESETS
from scandesk.warehouse import FIRST, LAST, SCALE, Warehouse

app = FastAPI(title="Scan cost desk")
STATIC = Path(__file__).parent / "static"
warehouse = Warehouse()
SHOWN = 50


class Compare(BaseModel):
    before: str = Field(max_length=guard.MAX_CHARS)
    after: str = Field(default="", max_length=guard.MAX_CHARS)
    runs_per_day: int = Field(default=24, ge=1, le=10000)


def _cell(v):
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def _one(sql: str) -> tuple[dict, list]:
    tree = guard.parse(sql, set(warehouse.schema))
    report = analyse(warehouse, tree)
    columns, rows = warehouse.run(guard.canonical(tree))
    cells = [[_cell(v) for v in r] for r in rows]
    return report | {"columns": columns, "rows": cells[:SHOWN], "row_count": len(rows)}, cells


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/start")
def start():
    return {
        "presets": PRESETS,
        "batches": load.BATCHES,
        "tables": {name: list(cols) for name, cols in warehouse.schema.items()},
        "first": str(FIRST),
        "last": str(LAST),
        "scale": SCALE,
    }


@app.post("/api/compare")
def compare(req: Compare):
    out, cells = {}, {}
    for side in ("before", "after"):
        sql = getattr(req, side)
        if side == "after" and not sql.strip():
            continue
        try:
            out[side], cells[side] = _one(sql)
        except ValueError as e:
            raise HTTPException(422, f"{'First' if side == 'before' else 'Second'} query: {e}") from None
        out[side]["usd_per_month"] = out[side]["usd_per_run"] * req.runs_per_day * 30
    if "after" in out:
        too_big = max(len(c) for c in cells.values()) > 5000
        out["same_answer"] = None if too_big else sorted(cells["before"]) == sorted(cells["after"])
    return out


@app.post("/api/load/{kind}")
def load_day(kind: str):
    try:
        return load.run(warehouse, kind)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
