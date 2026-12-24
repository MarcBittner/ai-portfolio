"""Three invented hires. Their state is made by running the engine, not typed in."""
from __future__ import annotations

from datetime import date

from .engine import run
from .world import Facts, Hire, World

TODAY = date(2026, 10, 15)
CHANGE_MESSAGE = ("Hi, good news. Omar's current employer lets him go early, so he can start on October 19 instead of "
                  "November 16. He also asks for a Mac instead of the Windows laptop. The rest of the offer stays as it is.")
OFFER_LETTER = ("Offer letter, signed October 14, 2026\nName: Petra Sund\nRole: Recruiter\nManager: Rosa Benn\n"
                "Start date: November 23, 2026\nBase salary: $78,000 a year\nLaptop: Mac")


def world_on(day: date) -> World:
    return World(today=day)


def new_hire(id: str, name: str, role: str, manager: str, start: date, salary: int, approved: int, **facts) -> Hire:
    return Hire(id=id, facts=Facts(name=name, role=role, manager=manager, start=start, salary=salary, **facts), approved=approved)


def sample_world() -> World:
    w = world_on(date(2026, 10, 12))
    w.hires = [new_hire("h1", "Tomas Reyes", "Support agent", "Rosa Benn", date(2026, 11, 2), 62_000, 64_000),
               new_hire("h2", "Ines Falk", "Data analyst", "Karl Oduya", date(2026, 11, 9), 128_000, 120_000),
               new_hire("h3", "Omar Lind", "Account manager", "Karl Oduya", date(2026, 11, 16), 84_000, 90_000)]
    run(w, "h3")
    w.today = date(2026, 10, 14)
    w.faults["laptop"] = "lost_answer"
    run(w, "h1")
    w.today = TODAY
    run(w, "h2")
    return w
