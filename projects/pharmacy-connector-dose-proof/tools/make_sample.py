"""Writes the invented sample files. Run: python tools/make_sample.py"""
import csv
import pathlib
import random

OUT = pathlib.Path(__file__).parent.parent / "src/doseproof/samples"
ING = {"hydrocortisone": ("hydrocortisone", "hydrocortisone", 1), "minoxidil": ("minoxidil", "minoxidil", 1),
       "melatonin": ("melatonin", "melatonin", 1),
       "liothyronine": ("liothyronine;t3", "liothyronine sodium", 1.0338),
       "naltrexone": ("naltrexone;ldn", "naltrexone hydrochloride", 1.1068),
       "sildenafil": ("sildenafil", "sildenafil citrate", 1.4048),
       "ketotifen": ("ketotifen", "ketotifen fumarate", 1.3751)}
BASE = {"liothyronine", "sildenafil", "ketotifen"}
SIG = {1: ["TAKE 1 TABLET AT BEDTIME", "TAKE 1 TABLET DAILY", "TAKE ONE TABLET EVERY MORNING", "TAKE 1 TABLET TWICE DAILY"],
       2: ["TAKE 2 TABLETS TWICE DAILY", "TAKE 2 TABLETS DAILY", "TAKE TWO TABLETS AT BEDTIME"], 3: ["TAKE 3 TABLETS DAILY"]}


def write(name, head, rows):
    with open(OUT / name, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def powder(rng, ing, mg, tablets, extra):
    return mg * tablets * (ING[ing][2] if ing in BASE else 1) * (1 + extra / 100) * rng.uniform(0.992, 1.008)


def site_one():
    rng = random.Random(7)
    # drug text, dose, unit cell, tablets per dose, count
    past = [
        ("HYDROCORTISONE TAB", 5, "MG", 1, 90), ("LIOTHYRONINE 7.5 MCG TAB", 7.5, "", 1, 90), ("MINOXIDIL TAB", 2.5, "MG", 1, 90),
        ("HYDROCORTISONE TAB", 10, "MG", 2, 120), ("NALTREXONE (LDN) TAB", 4.5, "MG", 1, 30), ("SILDENAFIL PED TAB", 10, "MG", 1, 90),
        ("MELATONIN TAB", 3, "MG", 1, 30), ("LIOTHYRONINE 5 MCG TAB", 5, "", 1, 60), ("HYDROCORTISONE TAB", 2.5, "", 1, 90),
        ("MINOXIDIL TAB", 1.25, "MG", 1, 90), ("NALTREXONE (LDN) TAB", 3, "MG", 1, 90), ("SILDENAFIL PED TAB", 20, "MG", 2, 180),
        ("MELATONIN TAB", 5, "MG", 1, 30), ("KETOTIFEN TAB", 1, "MG", 1, 60), ("LIOTHYRONINE TAB", 12.5, "MCG", 1, 90),
        ("HYDROCORTISONE TAB", 7.5, "MG", 3, 90), ("NALTREXONE (LDN) TAB", 1.5, "MG", 1, 30), ("MINOXIDIL TAB", 2.5, "MG", 1, 30),
        ("SILDENAFIL PED TAB", 5, "MG", 1, 90), ("HYDROCORTISONE TAB", 5, "", 1, 60), ("LIOTHYRONINE 10 MCG TAB", 10, "", 1, 90),
        ("MELATONIN TAB", 6, "MG", 2, 60), ("NALTREXONE (LDN) TAB", 4.5, "MG", 1, 90), ("MINOXIDIL TAB", 5, "MG", 1, 90),
        ("HYDROCORTISONE TAB", 5, "MG", 2, 60), ("MELATONIN TAB", 5, "MG", 1, 30), ("SILDENAFIL PED TAB", 10, "MG", 1, 90),
        ("LIOTHYRONINE 5 MCG TAB", 5, "", 1, 90), ("NALTREXONE (LDN) TAB", 3, "MG", 1, 30), ("HYDROCORTISONE TAB", 2.5, "MG", 1, 90),
        ("MINOXIDIL TAB", 2.5, "", 1, 90), ("MELATONIN TAB", 1, "MG", 1, 30), ("SILDENAFIL PED TAB", 5, "MG", 1, 60),
        ("LIOTHYRONINE TAB", 5, "MCG", 1, 30), ("HYDROCORTISONE TAB", 15, "MG", 2, 120), ("NALTREXONE (LDN) TAB", 4.5, "MG", 1, 30),
        ("MELATONIN TAB", 3, "MG", 1, 60), ("SILDENAFIL PED TAB", 10, "MG", 1, 90), ("MINOXIDIL TAB", 1.25, "MG", 1, 90),
        ("HYDROCORTISONE TAB", 5, "MG", 1, 90), ("LIOTHYRONINE 7.5 MCG TAB", 7.5, "", 1, 90), ("MELATONIN TAB", 3, "MG", 1, 90)]
    today = [
        ("HYDROCORTISONE TAB", 10, "MG", 2, 120), ("LIOTHYRONINE 7.5 MCG TAB", 7.5, "", 1, 90), ("SILDENAFIL PED TAB", 10, "MG", 1, 90),
        ("KETOTIFEN TAB", 1, "MG", 1, 60), ("MELATONIN TAB", 3, "MG", 1, 30), ("NALTREXONE (LDN) TAB", 4.5, "MG", 1, 90),
        ("MELATONIN TAB", 30, "MG", 1, 30), ("MINOXIDIL TAB", 2.5, "MG", 1, 90), ("HYDROCORTISONE TAB", 5, "MG", 9, 90),
        ("SILDENAFIL PED TAB", 20, "MG", 2, 180), ("HYDROCORTISONE TAB", 2.5, "MG", 1, 90), ("LIOTHYRONINE 5 MCG TAB", 5, "", 1, 60)]
    later = [
        ("HYDROCORTISONE TAB", 15, "MG", 2, 120), ("NALTREXONE (LDN) TAB", 3, "MG", 1, 30), ("SILDENAFIL PED TAB", 10, "MG", 2, 180),
        ("MINOXIDIL TAB", 1.25, "MG", 1, 90), ("MELATONIN TAB", 5, "MG", 1, 30)]
    head = ["RxNo", "PatientID", "DrugDescription", "Strength", "StrUnit", "QtyDisp", "DaysSupply", "SigText"]
    rows, sheets = [], []
    for n, (drug, dose, unit, each, count) in enumerate(past + today + later):
        rx = f"6041{18 + n:02d}-00"
        sig = "TAKE 1-2 TABLETS DAILY AS DIRECTED" if each == 9 else rng.choice(SIG[each])
        times = 2 if "TWICE" in sig else 1
        days = count // (times * (1 if each == 9 else each))
        rows.append([rx, f"P-{rng.randint(1000, 9999)}", drug, f"{dose:g}", unit, count, days, sig])
        if n >= len(past):
            continue
        ing = next(i for i, (w, *_) in ING.items() if any(x in drug.lower() for x in w.split(";")))
        mcg = "MCG" in drug or unit == "MCG"
        mg = dose / (1000 if mcg else 1) / each
        if n == 25:
            mg = 7.5  # the dose was raised by phone and nobody changed the order in the system
        pure = powder(rng, ing, mg, count, 5)
        potency = rng.choice([99.1, 99.4, 99.7, 100.0])
        dilution = 1000 if mcg else 1
        sheets.append([rx, f"L{rng.randint(200, 899)}", potency, f"1:{dilution}" if dilution > 1 else "1", count,
                       f"{pure / potency * 100 * dilution:.1f}", rng.choice(["RPh 1", "RPh 2"])])
    p, t = len(past), len(past) + len(today)
    write("one-past.csv", head, rows[:p])
    write("one-sheets.csv", ["RxNo", "LotNo", "PotencyPct", "Dilution", "TabletsMade", "PowderWeighed_mg", "CheckedBy"], sheets)
    # The export goes back a few days, so orders made by hand stand next to the new ones.
    back = [list(r) for r in rows[p - 18:p]]
    changed = next(r for r in back if r[2] == "HYDROCORTISONE TAB" and r[3] == "5" and "TABLETS" not in r[7])
    changed[5] = int(changed[5]) + 90
    write("one-today.csv", head, back + rows[p:t])
    # After the update the strength column holds one tablet, no longer the dose, and the unit is always filled.
    after = []
    for r, (drug, dose, unit, each, _) in zip(back + rows[p:], (past + today + later)[p - 18:]):
        r = list(r)
        r[3] = f"{dose / (1 if each == 9 else each):g}"
        r[4] = "MCG" if "MCG" in drug or unit == "MCG" else "MG"
        after.append(r)
    write("one-after.csv", head, after)
    write("one-ingredients.csv", ["name", "words in the drug name", "powder weighed", "powder per 1 of name"],
          [[k, *v] for k, v in ING.items()])


def site_two():
    rng = random.Random(11)
    past = [("Naltrexone 4.5", 4.5, 1, 30), ("Melatonin SR", 3, 1, 30), ("Melatonin SR", 5, 2, 60), ("Sildenafil", 20, 1, 30),
            ("Naltrexone 1.5", 1.5, 1, 90), ("Minoxidil", 2.5, 1, 90), ("Melatonin SR", 3, 2, 60), ("Sildenafil", 10, 1, 90),
            ("Minoxidil", 1.25, 2, 180), ("Naltrexone 3", 3, 1, 30), ("Sildenafil", 20, 1, 60), ("Minoxidil", 5, 1, 30),
            ("Melatonin SR", 5, 1, 90), ("Naltrexone 4.5", 4.5, 1, 90), ("Sildenafil", 10, 2, 60), ("Minoxidil", 2.5, 1, 30)]
    today = [("Naltrexone 4.5", 4.5, 1, 30), ("Melatonin SR", 5, 2, 60), ("Sildenafil", 20, 1, 30), ("Minoxidil", 1.25, 2, 180),
             ("Melatonin SR", 3, 1, 90), ("Minoxidil", 2.5, 1, 90)]
    head = ["Script #", "Drug", "Dose", "UOM", "Disp", "Directions"]
    rows, sheets = [], []
    for n, (drug, mg, each, count) in enumerate(past + today):
        rx = f"88{310 + n}"
        rows.append([rx, drug, f"{mg:g}", "mg", count, "Take 1 tablet nightly" if each == 1 else "Take 2 tablets nightly"])
        if n < len(past):
            ing = drug.split()[0].lower()
            sheets.append([rx, f"{powder(rng, ing, mg, count, 2) / 1000:.5f}"])
    write("two-past.csv", head, rows[:len(past)])
    write("two-sheets.csv", ["Script #", "Weighed (g)"], sheets)
    write("two-today.csv", head, rows[len(past) - 8:])
    write("two-ingredients.csv", ["name", "words in the drug name", "powder weighed", "powder per 1 of name"],
          [[k, *ING[k]] for k in ("naltrexone", "melatonin", "sildenafil", "minoxidil")])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    site_one()
    site_two()
