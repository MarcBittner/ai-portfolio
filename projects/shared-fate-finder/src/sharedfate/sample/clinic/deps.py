import hashlib
import hmac
from typing import Annotated

from clinic.database import get_session
from clinic.settings import SIGNING_KEY
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session


def sign(account_id: int) -> str:
    return hmac.new(SIGNING_KEY.encode(), str(account_id).encode(), hashlib.sha256).hexdigest()[:16]


async def current_account(authorization: Annotated[str, Header()]) -> int:
    account_id, _, signature = authorization.removeprefix("Bearer ").partition(".")
    if not account_id.isdigit() or not hmac.compare_digest(signature, sign(int(account_id))):
        raise HTTPException(401, "sign in first")
    return int(account_id)


CurrentAccount = Annotated[int, Depends(current_account)]
DbSession = Annotated[Session, Depends(get_session)]
