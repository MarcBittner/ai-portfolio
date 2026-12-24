import httpx
from clinic.settings import BANK_URL


def transfer(payout_id: int) -> str:
    answer = httpx.post(f"{BANK_URL}/transfers", json={"payout": payout_id}, timeout=30.0)
    answer.raise_for_status()
    return answer.json()["receipt"]
