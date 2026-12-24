from clinic.deps import CurrentAccount, DbSession
from clinic.models import Account
from clinic.texts import send_text
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/signin", tags=["Sign-in"])


@router.post("/code")
async def send_code(account_id: int):
    await send_text(account_id, "sign-in-code")
    return {"sent": True}


@router.get("/session")
async def check_session(account: CurrentAccount):
    return {"account": account}


@router.get("/me")
def me(account: CurrentAccount, session: DbSession):
    found = session.get(Account, account)
    if found is None:
        raise HTTPException(404, "no such account")
    return {"id": found.id, "since": found.created_at}
