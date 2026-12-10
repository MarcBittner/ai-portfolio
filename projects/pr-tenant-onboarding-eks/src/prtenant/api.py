from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import checks, evaluate, llm, manifests, review, spec
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="pr-tenant-onboarding-eks", docs_url=None, redoc_url=None)


class RequestIn(BaseModel):
    request: str = Field(min_length=10, max_length=600)


class FileIn(BaseModel):
    tenant_yaml: str = Field(min_length=10, max_length=2000)


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "anon"


def _load(text: str) -> dict:
    try:
        return spec.load(text)
    except spec.SpecError as exc:
        raise HTTPException(422, str(exc)) from exc


def _pull_request(t: dict) -> dict:
    return {"tenant": t["name"], "tenant_yaml": spec.dump(t), "files": manifests.render(t), **checks.evaluate(t)}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": [{"id": k, "title": t, "request": r} for k, (t, r) in SAMPLES.items()]}


@app.post("/api/draft")
def draft(body: RequestIn, request: Request) -> dict:
    reply, tier, label = llm.chat(spec.SYSTEM, body.request, spec.MAX_TOKENS, _visitor(request))
    proposed = spec.model_json(reply)
    if reply and not proposed:
        label = f"{label}: reply was not usable JSON, parser used"
    tenant, source, rejected = spec.draft(body.request, proposed)
    tenant = _load(spec.dump(tenant))
    return {**_pull_request(tenant), "source": source, "rejected": rejected, "model": {"tier": tier, "label": label}}


@app.post("/api/check")
def check(body: FileIn) -> dict:
    return _pull_request(_load(body.tenant_yaml))


@app.post("/api/fix")
def fix(body: FileIn) -> dict:
    before = _load(body.tenant_yaml)
    after = checks.repair(before)
    changed = [f"{k}: {before[k]} -> {after[k]}" for k in spec.FIELDS if before[k] != after[k]]
    return {**_pull_request(after), "changed": changed}


@app.post("/api/review")
def pr_review(body: FileIn, request: Request) -> dict:
    t = _load(body.tenant_yaml)
    return review.write(t, checks.evaluate(t), _visitor(request))


@app.post("/api/merge")
def merge(body: FileIn) -> dict:
    t = _load(body.tenant_yaml)
    result = checks.evaluate(t)
    if not result["mergeable"]:
        raise HTTPException(409, "merge refused: " + ", ".join(result["blocked_by"]))
    n = t["name"]
    return {"steps": [
        f"GitHub workflow: terraform apply created IAM role tenant-{n}",
        f"Argo CD synced tenants/{n}: namespace, quota, RBAC, service account",
        f"Istio: mutual TLS {t['mtls']}, only {', '.join(t['allow_from'])} may call in",
        f"external-secrets filled the app secret from {t['secrets_path']}",
        f"Prometheus and log views labelled tenant={n}",
        "Customer success notified: tenant ready",
    ], "note": "Simulated. No real cluster or AWS account is touched."}


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()
