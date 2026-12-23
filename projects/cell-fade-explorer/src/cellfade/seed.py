"""Invented cells. Fixed seeds, so every restart shows the same data."""
import numpy as np
from django.db import transaction

from cellfade.models import Cell, Cycle, Finding

# name, supplier, chemistry, temperature C, charge rate C, fade per cycle, knee cycle, dropout cycles
CELLS = [
    ("A-01", "Supplier A", "NMC811", 25, 1.0, 0.000150, None, ()),
    ("A-02", "Supplier A", "NMC811", 45, 1.0, 0.000260, None, ()),
    ("A-03", "Supplier A", "NMC811", 25, 2.0, 0.000190, 340, ()),
    ("B-01", "Supplier B", "NMC622", 25, 1.0, 0.000120, None, ()),
    ("B-02", "Supplier B", "NMC622", 25, 1.0, 0.000125, None, (212, 388)),
    ("B-03", "Supplier B", "NMC622", 45, 1.0, 0.000210, 420, ()),
    ("C-01", "Supplier C", "NMC532", 25, 0.5, 0.000095, None, ()),
    ("C-02", "Supplier C", "NMC532", 10, 2.0, 0.000230, 260, (301,)),
]
RATED_AH = 5.0
CYCLES = 500


def seed_of(cell_name):
    return [c[0] for c in CELLS].index(cell_name) + 11


@transaction.atomic
def load():
    Finding.objects.all().delete()
    Cycle.objects.all().delete()
    Cell.objects.all().delete()
    for index, (name, supplier, chemistry, temp, rate, fade, knee_at, dropouts) in enumerate(CELLS):
        rng = np.random.default_rng(index + 11)
        cell = Cell.objects.create(name=name, supplier=supplier, chemistry=chemistry, capacity_ah=RATED_AH,
                                   temperature_c=temp, charge_c_rate=rate)
        n = np.arange(1, CYCLES + 1)
        lost = fade * n
        if knee_at:
            lost = lost + fade * 4 * np.clip(n - knee_at, 0, None)
        capacity = RATED_AH * (1 - lost) + rng.normal(0, 0.004, n.size)
        resistance = 22 + 60 * lost + (temp < 20) * 6 + rng.normal(0, 0.15, n.size)
        efficiency = 0.9992 - 0.004 * np.gradient(lost) / fade * 0.1 + rng.normal(0, 0.0001, n.size)
        Cycle.objects.bulk_create(
            Cycle(cell=cell, number=int(i), discharge_ah=round(float(capacity[i - 1]), 4),
                  coulombic_efficiency=round(float(efficiency[i - 1]), 5),
                  resistance_mohm=round(float(resistance[i - 1]), 2),
                  max_temp_c=round(float(temp + 6 * rate + rng.normal(0, 0.3)), 1), dropout=int(i) in dropouts)
            for i in n)
