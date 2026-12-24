from clinic.database import SessionLocal
from clinic.deps import CurrentAccount, DbSession
from clinic.models import Appointment, Note
from clinic.notes import writer
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

router = APIRouter(prefix="/notes", tags=["Notes"])

TEMPLATES = ["first-visit", "progress", "closing"]


@router.get("/templates")
async def templates():
    return TEMPLATES


@router.get("/recent")
def recent(account: CurrentAccount, session: DbSession):
    rows = session.execute(
        select(Note.id, Appointment.starts_at)
        .join(Appointment, Appointment.id == Note.appointment_id)
        .order_by(Note.id.desc())
        .limit(10)
    )
    return [{"id": row.id, "starts_at": row.starts_at} for row in rows]


@router.get("/{note_id}")
def note(note_id: int, account: CurrentAccount, session: DbSession):
    found = session.get(Note, note_id)
    if found is None:
        raise HTTPException(404, "no such note")
    return {"id": found.id, "updated_at": found.updated_at}


@router.post("/{note_id}/draft")
def draft(note_id: int, account: CurrentAccount):
    with SessionLocal() as session:
        found = session.get(Note, note_id)
    if found is None:
        raise HTTPException(404, "no such note")
    return writer.draft(found.id, TEMPLATES[1])
