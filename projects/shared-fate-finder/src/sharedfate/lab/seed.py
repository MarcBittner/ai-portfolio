"""Tables and invented rows: ids and times only."""

from datetime import datetime, timedelta


def main() -> None:
    from clinic.database import engine
    from clinic.models import Account, Appointment, Base, Claim, Note, Payout, Therapist
    from sqlalchemy import insert, text

    day = datetime(2030, 1, 1, 8)
    ids = range(1, 401)
    with engine.begin() as connection:
        Base.metadata.drop_all(connection)
        Base.metadata.create_all(connection)
        connection.execute(insert(Account), [{"id": n, "created_at": day} for n in ids])
        connection.execute(insert(Therapist), [{"id": n, "city": n % 12} for n in range(1, 61)])
        connection.execute(insert(Appointment), [
            {"id": n, "therapist_id": n % 60 + 1, "starts_at": day + timedelta(hours=n), "minutes": 50} for n in ids])
        connection.execute(insert(Note), [{"id": n, "appointment_id": n, "updated_at": day} for n in ids])
        connection.execute(insert(Claim), [{"id": n, "appointment_id": n, "submitted_at": None} for n in ids])
        connection.execute(insert(Payout), [{"id": n, "therapist_id": n % 60 + 1, "sent_at": None} for n in ids])
        connection.execute(text("SELECT setval('appointments_id_seq', 1000)"))
    engine.dispose()
