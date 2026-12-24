"""Text messages for every area go through one sender."""

import httpx
from clinic.settings import TEXT_SENDER_URL
from fastapi import HTTPException

client = httpx.AsyncClient(base_url=TEXT_SENDER_URL, timeout=2.0)


async def send_text(account_id: int, template: str) -> None:
    try:
        answer = await client.post("/messages", json={"to": account_id, "template": template})
        answer.raise_for_status()
    except httpx.HTTPError as error:
        raise HTTPException(424, "the text sender did not answer in time") from error
