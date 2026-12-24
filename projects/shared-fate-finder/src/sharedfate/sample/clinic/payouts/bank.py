import httpx
from clinic.settings import BANK_URL

client = httpx.Client(base_url=BANK_URL, timeout=30.0)


def transfer(payout_id: int) -> str:
    answer = client.post("/transfers", json={"payout": payout_id})
    answer.raise_for_status()
    return answer.json()["receipt"]
