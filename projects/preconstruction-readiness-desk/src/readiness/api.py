import copy
import io
import threading
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from openpyxl import Workbook
from pydantic import BaseModel

from . import ai, data, rules

app = FastAPI(title="Preconstruction readiness desk")
STATIC = Path(__file__).parent / "static"
lock = threading.Lock()
state: dict = {}


def reset() -> None:
    packages = copy.deepcopy(data.PACKAGES)
    state.update(packages=packages, log=[],
                 found=Counter(f["group"] for p in packages for f in rules.findings(p)),
                 clean_at_start={p["id"] for p in packages if not rules.findings(p)})


reset()


def find(package_id: str) -> dict:
    for p in state["packages"]:
        if p["id"] == package_id:
            return p
    raise HTTPException(404, "No such package")


def board() -> dict:
    packages = [{**p, "findings": rules.findings(p),
                 "loss_db": rules.loss_db(p["fiber_km"], p["splices"], p["connector_pairs"]),
                 "fill": round(100 * rules.conduit_fill(p["cables"], p["cable_od_in"], p["conduit_id_in"]))}
                for p in sorted(state["packages"], key=lambda p: p["due_days"])]
    released = [p for p in packages if p["released"]]
    return {"packages": packages,
            "workload": rules.workload(state["packages"], data.ENGINEERS),
            "kpis": {"released": len(released), "total": len(packages),
                     "first_pass": sum(p["id"] in state["clean_at_start"] for p in released),
                     "open_findings": sum(len(p["findings"]) for p in packages),
                     "found_by_group": state["found"].most_common()},
            "log": state["log"]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/board")
def get_board():
    return board()


@app.post("/api/reset")
def post_reset():
    with lock:
        reset()
        return board()


@app.post("/api/packages/{package_id}/fix/{code}")
def fix(package_id: str, code: str):
    with lock:
        p = find(package_id)
        f = next((f for f in rules.findings(p) if f["code"] == code), None)
        if not f:
            raise HTTPException(409, "That finding is already closed")
        rules.apply_fix(p, code)
        state["log"].insert(0, {"package": package_id, "standard": f["standard"], "action": f["fix"]})
        del state["log"][50:]
        return board()


@app.post("/api/packages/{package_id}/release")
def release(package_id: str):
    with lock:
        p = find(package_id)
        open_count = len(rules.findings(p))
        if open_count:
            raise HTTPException(409, f"{open_count} open findings block release")
        p["released"] = True
        return board()


class Assignment(BaseModel):
    engineer: str


@app.post("/api/packages/{package_id}/assign")
def assign(package_id: str, body: Assignment):
    if body.engineer not in {e["id"] for e in data.ENGINEERS}:
        raise HTTPException(422, "No such engineer")
    with lock:
        find(package_id)["engineer"] = body.engineer
        return board()


@app.post("/api/packages/{package_id}/rfi/{code}")
def rfi(package_id: str, code: str, request: Request):
    p = find(package_id)
    f = next((f for f in rules.findings(p) if f["code"] == code), None)
    if not f:
        raise HTTPException(409, "That finding is already closed")
    visitor = request.client.host if request.client else ""
    return ai.draft_rfi(p["id"], p["name"], f["standard"], f["evidence"], visitor)


@app.get("/api/review.xlsx")
def export():
    b = board()
    wb = Workbook()
    ws = wb.active
    ws.title = "Findings"
    ws.append(["Package", "Name", "Bid due (days)", "Status", "Group", "Standard", "Evidence", "Fix"])
    for p in b["packages"]:
        status = "Released" if p["released"] else "Blocked" if p["findings"] else "Ready"
        for f in p["findings"] or [{"group": "", "standard": "", "evidence": "", "fix": ""}]:
            ws.append([p["id"], p["name"], p["due_days"], status, f["group"], f["standard"], f["evidence"], f["fix"]])
    load = wb.create_sheet("Workload")
    load.append(["Engineer", "Weekly hours", "Assigned hours", "Load %", "Packages"])
    for e in b["workload"]:
        load.append([e["name"], e["hours"], e["assigned"], e["load"], ", ".join(e["packages"])])
    for sheet, widths in ((ws, [10, 32, 14, 10, 20, 44, 70, 46]), (load, [14, 14, 16, 10, 34])):
        for i, width in enumerate(widths):
            sheet.column_dimensions["ABCDEFGH"[i]].width = width
    out = io.BytesIO()
    wb.save(out)
    return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": "attachment; filename=readiness-review.xlsx"})
