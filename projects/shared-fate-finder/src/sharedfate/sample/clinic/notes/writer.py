import httpx
from clinic.settings import WRITER_URL

client = httpx.Client(base_url=WRITER_URL, timeout=30.0)


def draft(note_id: int, template: str) -> dict:
    answer = client.post("/drafts", json={"note": note_id, "template": template})
    answer.raise_for_status()
    return answer.json()
