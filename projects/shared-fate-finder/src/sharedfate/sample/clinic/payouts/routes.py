from datetime import datetime

from clinic.deps import CurrentAccount, DbSession
from clinic.models import Payout
from clinic.payouts import bank
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/payouts", tags=["Payouts"])


@router.get("/calendar")
async def calendar():
    return {"days": [1, 15]}


@router.get("/{payout_id}")
def payout_state(payout_id: int, account: CurrentAccount, session: DbSession):
    payout = session.get(Payout, payout_id)
    if payout is None:
        raise HTTPException(404, "no such payout")
    return {"id": payout.id, "sent": payout.sent_at is not None}


@router.post("/{payout_id}/send")
def send(payout_id: int, account: CurrentAccount, session: DbSession):
    payout = session.get(Payout, payout_id)
    if payout is None:
        raise HTTPException(404, "no such payout")
    receipt = bank.transfer(payout.id)
    payout.sent_at = datetime(2030, 1, 1)
    session.commit()
    return {"id": payout.id, "receipt": receipt}
