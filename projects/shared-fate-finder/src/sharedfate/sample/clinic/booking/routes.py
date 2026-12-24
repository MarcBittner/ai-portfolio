from datetime import datetime, timedelta

from clinic.deps import CurrentAccount, DbSession
from clinic.models import Appointment
from clinic.texts import send_text
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

router = APIRouter(prefix="/appointments", tags=["Booking"])


class Booking(BaseModel):
    therapist_id: int
    starts_at: datetime


@router.post("", status_code=201)
def book(booking: Booking, account: CurrentAccount, session: DbSession):
    # A repeated request for the same slot moves the booking instead of making a second one.
    row = insert(Appointment).values(therapist_id=booking.therapist_id, starts_at=booking.starts_at, minutes=50)
    row = row.on_conflict_do_update(index_elements=["therapist_id", "starts_at"], set_={"minutes": 50})
    booked = session.execute(row.returning(Appointment.id)).scalar_one()
    session.commit()
    return {"id": booked}


@router.get("/day")
def day(date: datetime, account: CurrentAccount, session: DbSession):
    within = Appointment.starts_at.between(date, date + timedelta(days=1))
    return {"ids": list(session.scalars(select(Appointment.id).where(within).limit(50)))}


@router.get("/{appointment_id}")
def appointment(appointment_id: int, account: CurrentAccount, session: DbSession):
    found = session.get(Appointment, appointment_id)
    if found is None:
        raise HTTPException(404, "no such appointment")
    return {"id": found.id, "starts_at": found.starts_at, "minutes": found.minutes}


@router.post("/{appointment_id}/reminder")
async def remind(appointment_id: int, account: CurrentAccount):
    await send_text(account, "appointment-reminder")
    return {"sent": True}
