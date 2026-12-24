from clinic.booking.routes import router as booking
from clinic.claims.routes import router as claims
from clinic.find.routes import router as find
from clinic.notes.routes import router as notes
from clinic.payouts.routes import router as payouts
from clinic.signin.routes import router as signin
from fastapi import FastAPI

app = FastAPI(title="Clinic")
app.include_router(signin)
app.include_router(find)
app.include_router(booking)
app.include_router(notes)
app.include_router(claims)
app.include_router(payouts)
