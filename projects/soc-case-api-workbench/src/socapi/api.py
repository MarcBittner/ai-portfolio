from collections import OrderedDict
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from socapi import contract, feedback, review
from socapi.data import BRIEFS, CHANGES, REVIEWS, TENANTS, seed_alerts

app = FastAPI(title="soc-case-api-workbench", version="1.0.0")
MAX_SESSIONS = 200


class Store:
    def __init__(self) -> None:
        self.alerts = seed_alerts()
        self.cases: dict[str, dict] = {}
        self.idem: dict[tuple[str, str], dict] = {}


STORES: OrderedDict[str, Store] = OrderedDict()


def store_for(x_session: str = Header(default="anon")) -> Store:
    sid = x_session[:64]
    if sid not in STORES:
        STORES[sid] = Store()
        while len(STORES) > MAX_SESSIONS:
            STORES.popitem(last=False)
    STORES.move_to_end(sid)
    return STORES[sid]


def tenant_of(x_tenant: str = Header(default="")) -> str:
    if x_tenant not in TENANTS:
        raise HTTPException(401, "send a known X-Tenant header")
    return x_tenant


class Alert(BaseModel):
    id: str
    title: str
    severity: str
    source: str
    status: str
    dedup_key: str
    created: str


class AlertPage(BaseModel):
    items: list[Alert]
    next_cursor: str | None


class BulkCloseRequest(BaseModel):
    dedup_key: str = Field(min_length=3, max_length=80)
    reason: str = Field(min_length=3, max_length=200)


class BulkCloseResult(BaseModel):
    closed: list[str]
    skipped: list[str]
    replayed: bool


class CaseRequest(BaseModel):
    alert_id: str
    title: str = Field(min_length=3, max_length=120)


class Case(BaseModel):
    id: str
    alert_id: str
    title: str
    status: str


v1 = APIRouter(prefix="/api/v1")


def mine(s: Store, tenant: str) -> list[dict]:
    return sorted((a for a in s.alerts.values() if a["tenant"] == tenant), key=lambda a: a["id"])


@v1.get("/alerts", response_model=AlertPage)
def list_alerts(status: str | None = None, severity: str | None = None, limit: int = Query(25, ge=1, le=100), cursor: str = "",
                tenant: str = Depends(tenant_of), s: Store = Depends(store_for)) -> dict:
    rows = [a for a in mine(s, tenant) if (not status or a["status"] == status) and (not severity or a["severity"] == severity) and a["id"] > cursor]
    page = rows[:limit]
    return {"items": page, "next_cursor": page[-1]["id"] if len(rows) > limit else None}


@v1.get("/alerts/{alert_id}", response_model=Alert)
def get_alert(alert_id: str, tenant: str = Depends(tenant_of), s: Store = Depends(store_for)) -> dict:
    a = s.alerts.get(alert_id)
    if not a or a["tenant"] != tenant:
        raise HTTPException(404, "no such alert")
    return a


@v1.post("/alerts/bulk-close", response_model=BulkCloseResult)
def bulk_close(body: BulkCloseRequest, idempotency_key: str = Header(min_length=4, max_length=64),
               tenant: str = Depends(tenant_of), s: Store = Depends(store_for)) -> dict:
    prior = s.idem.get((tenant, idempotency_key))
    if prior:
        return {**prior, "replayed": True}
    closed, skipped = [], []
    for a in mine(s, tenant):
        if a["dedup_key"] != body.dedup_key:
            continue
        if a["status"] == "open":
            a["status"] = "closed"
            closed.append(a["id"])
        else:
            skipped.append(a["id"])
    result = {"closed": closed, "skipped": skipped, "replayed": False}
    s.idem[(tenant, idempotency_key)] = result
    return result


@v1.post("/cases", response_model=Case, status_code=201)
def open_case(body: CaseRequest, tenant: str = Depends(tenant_of), s: Store = Depends(store_for)) -> dict:
    a = s.alerts.get(body.alert_id)
    if not a or a["tenant"] != tenant:
        raise HTTPException(404, "no such alert")
    case = {"id": f"CS-{len(s.cases) + 1}", "alert_id": a["id"], "title": body.title, "status": "open"}
    s.cases[case["id"]] = {**case, "tenant": tenant}
    return case


@v1.get("/cases/{case_id}", response_model=Case)
def get_case(case_id: str, tenant: str = Depends(tenant_of), s: Store = Depends(store_for)) -> dict:
    c = s.cases.get(case_id)
    if not c or c["tenant"] != tenant:
        raise HTTPException(404, "no such case")
    return c


app.include_router(v1)

BASELINE = contract.snapshot(app.openapi())


class ThemeIn(BaseModel):
    theme: str


class Pick(BaseModel):
    id: str = Field(max_length=8)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/meta")
def meta() -> dict:
    return {"tenants": TENANTS, "changes": [{"id": c["id"], "title": c["title"]} for c in CHANGES],
            "reviews": [{"id": r["id"], "title": r["title"]} for r in REVIEWS]}


@app.post("/api/feedback/read")
def read_feedback(x_session: str = Header(default="anon")) -> dict:
    return feedback.read_notes(x_session[:64])


@app.post("/api/feedback/brief")
def make_brief(body: ThemeIn, x_session: str = Header(default="anon")) -> dict:
    if body.theme not in BRIEFS:
        raise HTTPException(404, "no brief for that theme")
    return feedback.brief(body.theme, feedback.last_rows(x_session[:64]), x_session[:64])


@app.post("/api/contract/check")
def check_contract(body: Pick) -> dict:
    if body.id not in {c["id"] for c in CHANGES}:
        raise HTTPException(404, "unknown change")
    return contract.check(BASELINE, body.id)


@app.post("/api/review")
def review_change(body: Pick, x_session: str = Header(default="anon")) -> dict:
    if body.id not in {r["id"] for r in REVIEWS}:
        raise HTTPException(404, "unknown change")
    return review.review(body.id, x_session[:64])


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")
