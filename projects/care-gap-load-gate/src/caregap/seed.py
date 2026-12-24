"""Build the invented practices, patients, claim history and fourteen nights of load history."""

import datetime as dt

from django.db import connection, transaction
from django.utils import timezone

from .models import Batch, CodeMap, Patient, Practice
from .pipeline import rebuild_gaps

PRACTICES = [
    ("Cedar Hollow Family Medicine", "Millbrook"),
    ("Juniper Street Primary Care", "Eastvale"),
    ("Two Rivers Internal Medicine", "Carver"),
    ("Sunfield Community Health", "Dover Flats"),
    ("Larkspur Physicians", "North Alder"),
    ("Blue Heron Clinic", "Wexley"),
]
FIRST = ["Ada", "Ben", "Cora", "Dev", "Elena", "Frank", "Gita", "Hugo", "Ines", "Jamal", "Kira", "Luis", "Mona", "Nils", "Opal"]
LAST = ["Abbott", "Barros", "Chen", "Dalal", "Eberle", "Fontaine", "Grady", "Hale", "Iqbal", "Juarez", "Kemp", "Lind", "Moreau"]
CODE_MEASURES = {"83036": "a1c", "BP-CHECK": "bp", "99213": "bp", "G0438": "wellness", "G0439": "wellness"}
PATIENTS = 6000
CLAIM_LINES = 150000


def seed():
    with transaction.atomic():
        if Practice.objects.exists():
            return False
        practices = [Practice.objects.create(name=n, town=t) for n, t in PRACTICES]
        Patient.objects.bulk_create(
            Patient(
                practice=practices[i % len(practices)],
                member_id=f"M{i:07d}",
                name=f"{FIRST[i % len(FIRST)]} {LAST[(i // len(FIRST)) % len(LAST)]}",
                diabetic=i % 7 in (0, 3),
                hypertensive=i % 5 in (1, 2),
            )
            for i in range(PATIENTS)
        )
        CodeMap.objects.bulk_create(CodeMap(source_code=c, measure=m) for c, m in CODE_MEASURES.items())
        with connection.cursor() as cur:
            cur.execute(
                """
                WITH p AS (SELECT id, row_number() OVER (ORDER BY member_id) - 1 AS n FROM caregap_patient)
                INSERT INTO caregap_claimline (claim_key, patient_id, source_code, service_date)
                SELECT 'H' || g, p.id,
                       (ARRAY['99213','G0438','G0439','83036','BP-CHECK','99213'])[1 + (g / 7 + g) %% 6],
                       DATE '2026-12-14' - ((g * 7919 + p.n * 31) %% 720)::int
                  FROM generate_series(0, %s - 1) g
                  JOIN p ON p.n = (g * 37 + g / 6000 * 11) %% %s
                 WHERE p.n %% 9 <> 0 OR (g * 7919 + p.n * 31) %% 720 > 400
                """,
                [CLAIM_LINES, PATIENTS],
            )
            rebuild_gaps(cur)
        _history()
        with connection.cursor() as cur:
            cur.execute("ANALYZE")
    return True


def _history():
    sizes = [3050, 2980, 3110, 2900, 3020, 2870, 2950, 3080, 3000, 2990, 3040, 2930, 3060, 3010]
    start = timezone.now() - dt.timedelta(days=len(sizes))
    for day, rows in enumerate(sizes):
        batch = Batch.objects.create(
            scenario="history", file_name="plan_claims_nightly.csv", status="published", rows_received=rows,
            rows_new=rows, sample_history=True,
        )
        Batch.objects.filter(id=batch.id).update(received_at=start + dt.timedelta(days=day))
