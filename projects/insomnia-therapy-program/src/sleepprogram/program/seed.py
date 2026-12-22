import random
from datetime import timedelta

from django.db import connection, transaction

from . import rules, services
from .models import CheckIn, LessonDone, OperationRecord, Patient, SleepNight

PLAN = [("Northwind Health Plan", 14), ("Harbor Employer Group", 9), ("Lakeside Pilot Clinic", 3)]
NAMES = (
    "Maya Jonah Priya Luis Hana Omar Greta Theo Amara Felix Nadia Ruben Ines Kofi Sara Viktor Leila Mateo "
    "June Arjun Dana Emil Rosa Caleb Yuki Bruno"
).split()


def _split(total: int, size: int, top: int) -> list[int]:
    answers = [total // size] * size
    for i in range(total % size):
        answers[i] += 1
    return [min(top, a) for a in answers]


@transaction.atomic
def reset() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(7)")
        tables = ", ".join(m._meta.db_table for m in (SleepNight, CheckIn, LessonDone, Patient, OperationRecord))
        cursor.execute(f"TRUNCATE {tables} RESTART IDENTITY")
    rng = random.Random(11)
    today = services.today()
    sponsors = [s for s, count in PLAN for _ in range(count)]
    for i, sponsor in enumerate(sponsors):
        week = 3 if i == 0 else rng.randint(1, rules.WEEKS)
        efficiency = 0.78 if i == 0 else rng.uniform(0.70, 0.94)
        p = Patient.objects.create(name=f"{NAMES[i]} {chr(65 + (i * 7) % 26)}.", sponsor=sponsor, week=week,
                                   window_minutes=390 if i == 0 else rng.choice([360, 390, 420, 450]))
        quiet = i % 9 == 4
        for back in range(1, 15):
            if (quiet and back < 6) or (i and rng.random() < 0.1):
                continue
            in_bed = p.window_minutes + rng.randint(0, 40)
            asleep = int(in_bed * min(0.97, efficiency + rng.uniform(-0.05, 0.05)))
            SleepNight.objects.create(patient=p, date=today - timedelta(days=back), minutes_in_bed=in_bed,
                                      minutes_asleep=asleep, client_key=f"seed-night-{p.pk}-{back}")
        score = 19 if i == 0 else rng.randint(13, 24)
        step = 2 if i == 0 else rng.choice([-1, 1, 3, 4, 5, 6])
        for w in range(1, week):
            mood = 4 if i == 7 and w == week - 1 else rng.randint(0, 2)
            CheckIn.objects.create(patient=p, week=w, isi_answers=_split(score, 7, 4), isi_score=score,
                                   mood_score=mood, client_key=f"seed-check-{p.pk}-{w}")
            LessonDone.objects.create(patient=p, week=w)
            score = max(2, min(28, score - step))
