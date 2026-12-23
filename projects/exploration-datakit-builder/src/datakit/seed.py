"""Invented collars, lab files and field notes. The same every time."""
import csv
import io
import random

from django.db import transaction

from . import pipeline
from .models import Hole, Interval, Note, Rejected, SourceFile

PROSPECTS = {"North Ridge": (510_900, 8_652_800, range(1, 9)), "Mill Creek": (513_700, 8_650_500, range(9, 17)),
             "South Basin": (511_000, 8_648_200, range(17, 25))}
RICH = {"North Ridge": 1.1, "Mill Creek": 0.5, "South Basin": 2.0}


def hid(n: int) -> str:
    return f"KD{n:03d}"


def assays(rng, numbers, prospect):
    for n in numbers:
        top = rng.randrange(40, 160, 2)
        for k in range(5):
            a = top + k * 12 + rng.randrange(0, 4)
            cu = max(0.02, rng.lognormvariate(0, 0.7) * RICH[prospect] * (0.3 + 0.35 * (k in (1, 2, 3))))
            yield hid(n), a, a + rng.choice((3, 4, 6)), round(cu, 2), round(cu * rng.uniform(150, 500)), \
                round(rng.uniform(5, 90))


def table(header: list[str], rows: list[list]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


def files() -> list[tuple[str, str, str, str]]:
    rng = random.Random(7)
    first = []
    for prospect in ("North Ridge", "Mill Creek"):
        for i, (hole, a, b, cu, co, _) in enumerate(assays(rng, PROSPECTS[prospect][2], prospect)):
            first.append([hole, f"A-{hole[2:]}-{i % 5 + 1}", a, b, cu, co])
    second = []
    for i, (hole, a, b, cu, co, ni) in enumerate(assays(rng, PROSPECTS["South Basin"][2], "South Basin")):
        second.append([f"{hole[:2].lower()}-{hole[2:]}", f"B-{hole[2:]}-{i % 5 + 1}", round(a / 0.3048, 1),
                       round(b / 0.3048, 1), round(cu * 10_000), co, ni if i % 9 else "<5"])
    # The faults a real lab file arrives with: a mistyped hole, swapped depths, a units slip, a repeat.
    second[11][0] = "kd-0I9"
    second[17][2], second[17][3] = second[17][3], second[17][2]
    second[23][4] = second[23][4] * 100
    second.insert(30, list(second[29]))
    return [
        ("lab-a", "lab_a_assays.csv", "Lab A, percent and metres",
         table(["HoleID", "SampleID", "From_m", "To_m", "Cu_pct", "Co_ppm"], first)),
        ("lab-b", "lab_b_results.csv", "Lab B, parts per million and feet",
         table(["hole", "sample no", "depth from (ft)", "depth to (ft)", "Copper ppm", "Cobalt ppm", "Ni ppm"],
               second)),
    ]


NOTES = [
    (2, 96, "Disseminated chalcopyrite along bedding in grey dolomitic shale. Looks continuous with the hole to the west."),
    (3, 141, "Strongly weathered saprolite with malachite staining. Core recovery poor, treat depths with care."),
    (5, 118, "Bornite and chalcopyrite in quartz veins cutting the shale. Best looking core of the week."),
    (7, 77, "Fault zone, core badly broken over several metres. Groundwater inflow while drilling."),
    (10, 132, "Barren sandstone footwall. No visible sulphides."),
    (11, 164, "Pink cobalt bloom and minor carrollite on fracture faces."),
    (14, 89, "Oxidised zone, malachite and iron oxides, no fresh sulphide above this depth."),
    (15, 150, "Weak disseminated chalcopyrite, thinner than predicted by the section."),
    (18, 122, "Coarse bornite and chalcocite over a wide zone. Flag this hole for a follow-up step out to the south."),
    (19, 138, "Massive chalcocite bands with carrollite. Hole ID was smudged on the tray label."),
    (21, 104, "Bornite in black shale, grade appears to increase down hole."),
    (22, 171, "Fractured dolomite with water loss. Casing needed before deepening."),
    (23, 95, "Chalcopyrite stringers near the upper contact, pentlandite not observed."),
    (24, 156, "Shale unit pinches out here. The model surface should be moved up."),
]


@transaction.atomic
def reset() -> None:
    for model in (Note, Interval, Rejected, SourceFile, Hole):
        model.objects.all().delete()
    rng = random.Random(11)
    for prospect, (east, north, numbers) in PROSPECTS.items():
        for i, n in enumerate(numbers):
            Hole.objects.create(hole_id=hid(n), prospect=prospect,
                                easting=east + (i % 4) * 620 + rng.randrange(-60, 60),
                                northing=north + (i // 4) * 560 + rng.randrange(-60, 60))
    for slug, name, sender, text in files():
        SourceFile.objects.create(slug=slug, name=name, sender=sender, text=text)
    holes = {h.hole_id: h for h in Hole.objects.all()}
    for n, depth, text in NOTES:
        Note.objects.create(hole=holes[hid(n)], depth_m=depth, author=("Field geologist A", "Field geologist B")[n % 2],
                            text=text)
    pipeline.load("lab-a")
