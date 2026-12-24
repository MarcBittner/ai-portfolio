import csv
import io
import json
import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import letter
from .actions import Refused, act
from .engine import review
from .sample import sample
from .tables import CaseError, read_case

MAX_BODY = 1_000_000
app = FastAPI(title="Guard force invoice desk")


@app.exception_handler(CaseError)
def case_error(_: Request, e: CaseError):
    return JSONResponse({"detail": str(e), "problems": e.problems}, 422)


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, 409)


async def body(request: Request) -> dict:
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BODY:
            raise HTTPException(413, "The files are larger than 1 MB together.")
    try:
        got = json.loads(bytes(data))
        case = got["case"]
        ok = (isinstance(case["tables"], dict) and all(isinstance(v, str) for v in case["tables"].values())
              and isinstance(case["terms"], dict) and isinstance(case.get("rulings", []), list)
              and all(isinstance(r, dict) for r in case.get("rulings", [])) and isinstance(got.get("action", {}), dict))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError):
        ok = False
    if not ok:
        raise HTTPException(422, "Send a case with tables, terms and rulings.")
    return got


Sent = Annotated[dict, Depends(body)]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"case": sample()}


@app.post("/api/review")
def post_review(got: Sent):
    return review(read_case(got["case"]))


@app.post("/api/decide")
def post_decide(got: Sent):
    try:
        return act(got["case"], got.get("action") or {})
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@app.post("/api/letter")
def post_letter(got: Sent):
    return letter.write(review(read_case(got["case"])))


def safe(cell: str) -> str:
    """A spreadsheet runs a cell that starts like a formula."""
    return "'" + cell if cell[:1] in "=+-@\t\r" and cell else cell


@app.post("/api/decision.csv")
def post_decision(got: Sent):
    case = read_case(got["case"])
    r = review(case)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["line", "officer", "post", "billed", "payable", "disputed", "held", "reasons", "decided_on"])
    for ln, row in zip(case.lines, r["lines"], strict=True):
        why = "; ".join(f"{f['title']} {f['cents'] / 100:.2f}" for f in r["findings"] if f["line"] == ln.id)
        told = "; ".join(f"{x['kind'].replace('_', ' ')}: {x['reference']}" for x in case.rulings if x["line"] == ln.id)
        w.writerow([safe(ln.id), safe(ln.officer), safe(ln.post),
                    *(f"{row[k] / 100:.2f}" for k in ("billed", "payable", "disputed", "held")), why, safe(told)])
    m = r["money"]
    w.writerow(["SERVICE CREDIT", "", "", "", f"{-m['credit'] / 100:.2f}", "", "", "", ""])
    w.writerow(["PAY NOW", "", "", f"{m['billed'] / 100:.2f}", f"{m['pay_now'] / 100:.2f}", f"{m['disputed'] / 100:.2f}",
                f"{m['held'] / 100:.2f}", "", ""])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"content-disposition": 'attachment; filename="payment-decision.csv"'})


dist = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
