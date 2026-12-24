import httpx
from clinic.settings import WRITER_URL


def draft(note_id: int, template: str) -> dict:
    answer = httpx.post(f"{WRITER_URL}/drafts", json={"note": note_id, "template": template}, timeout=30.0)
    answer.raise_for_status()
    return answer.json()
