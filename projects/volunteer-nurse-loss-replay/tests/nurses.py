"""Small hand-made records for the tests. All made up."""

from datetime import date

from nurseloss.records import Record
from nurseloss.statuses import TABLE

# The words each office writes, by the state they stand for (the first word listed for that state).
SAY = {office: {} for office in TABLE}
for office, words in TABLE.items():
    for word, state in words.items():
        SAY[office].setdefault(state, word)


def d(month: int, day: int) -> date:
    return date(2026, month, day)


MARCH, NOVEMBER = date(2026, 3, 1), date(2026, 11, 10)


def nurse(name="N", office="uk", *, created=MARCH, heard=NOVEMBER, born=date(1990, 1, 1), first=None, last=None,
          email=None, phone=None, register="GB", number=None, role="Nurse", country="United Kingdom", **steps):
    """`steps` names a state and the day it was written, in the order given."""
    history = [(created, SAY[office]["started"])] + [(day, SAY[office][state]) for state, day in steps.items()]
    return Record(id=name, office=office, first=first or name, last=last or f"{name}son", born=born,
                  email=f"{name}@example.org" if email is None else email,
                  phone=f"+44 7700 {abs(hash(name)) % 900000}" if phone is None else phone, country=country,
                  role=role, register=register, number=f"SAMPLE-{register}-{name}" if number is None else number,
                  created=created, history=sorted(history, key=lambda x: x[0]), heard=heard)
