import httpx
from clinic.deps import DbSession
from clinic.models import Appointment
from clinic.settings import PLACES_URL
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

router = APIRouter(prefix="/therapists", tags=["Find a therapist"])
places = httpx.AsyncClient(base_url=PLACES_URL, timeout=2.0)

# The directory changes a few times a day, so every process keeps a copy.
DIRECTORY = [{"id": n, "city": n % 12} for n in range(1, 61)]


@router.get("")
async def search(city: int):
    try:
        near = (await places.get("/near", params={"city": city})).json()["cities"]
    except httpx.HTTPError as error:
        raise HTTPException(424, "the places service did not answer in time") from error
    return [t for t in DIRECTORY if t["city"] in near]


@router.get("/cities")
async def cities():
    return sorted({t["city"] for t in DIRECTORY})


@router.get("/{therapist_id}")
async def profile(therapist_id: int):
    if not 1 <= therapist_id <= len(DIRECTORY):
        raise HTTPException(404, "no such therapist")
    return DIRECTORY[therapist_id - 1]


@router.get("/{therapist_id}/openings")
def openings(therapist_id: int, session: DbSession):
    taken = session.scalars(select(Appointment.starts_at).where(Appointment.therapist_id == therapist_id).limit(50))
    return {"taken": list(taken)}
