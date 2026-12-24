"""Claims to insurers."""

from datetime import datetime

import requests
from clinic.database import SessionLocal
from clinic.deps import CurrentAccount, DbSession
from clinic.models import Claim
from clinic.settings import INSURER_URL
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool

router = APIRouter(prefix="/claims", tags=["Claims"])

SERVICE_CODES = {"first-visit": 90791, "short-visit": 90834, "long-visit": 90837}


def mark_submitted(claim_id: int) -> bool:
    with SessionLocal() as session:
        claim = session.get(Claim, claim_id)
        if claim is None:
            return False
        claim.submitted_at = datetime(2030, 1, 1)
        session.commit()
        return True


@router.get("/codes")
async def codes():
    return SERVICE_CODES


@router.get("/{claim_id}")
def claim_state(claim_id: int, account: CurrentAccount, session: DbSession):
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "no such claim")
    return {"id": claim.id, "submitted": claim.submitted_at is not None}


@router.post("/{claim_id}/submit")
async def submit(claim_id: int, account: CurrentAccount):
    if not await run_in_threadpool(mark_submitted, claim_id):
        raise HTTPException(404, "no such claim")
    form = {"claim": claim_id, "code": SERVICE_CODES["long-visit"]}
    answer = requests.post(f"{INSURER_URL}/claims", json=form)
    answer.raise_for_status()
    return {"id": claim_id, "reference": answer.json()["reference"]}
