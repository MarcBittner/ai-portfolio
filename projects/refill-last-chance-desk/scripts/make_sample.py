"""Writes the invented sample files. Same seed, same files: python scripts/make_sample.py"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from refill import load, pdc

R = random.Random(41)
OUT = Path(__file__).parents[1] / "src/refill/sample"
TODAY = date(2026, 10, 12)
claims, members, stays = [], [], []
rx = 700100


def fill(m, d, drug, n, back=False):
    global rx
    rx += R.randint(1, 9)
    claims.append((d, m, rx, drug, n, "B1"))
    if back:
        claims.append((d, m, rx, drug, n, "B2"))


for i in range(120):
    m = f"M-{1001 + i}"
    end = date(2026, 12, 31)
    if i in (17, 40):
        end = date(2026, 11, 30)
    members.append((m, end if end.month != 12 else ""))
    if R.random() < 0.28:
        a = date(2026, 2, 1) + timedelta(days=R.randint(0, 200))
        stays.append((m, a, a + timedelta(days=R.randint(5, 24))))
    kind = R.choices(["steady", "slipping", "poor"], [34, 46, 20])[0]
    for measure in R.sample(["statin", "ras", "diabetes"], R.choices([1, 2, 3], [55, 32, 13])[0]):
        drugs = load.DRUGS[measure][:4]
        drug = R.choice(drugs)
        n = R.choice([30, 90, 90])
        d = date(2026, 1, 1) + timedelta(days=R.randint(1, 45))
        while d <= TODAY:
            fill(m, d, drug, n, back=R.random() < 0.035)
            late = {"steady": R.randint(-6, 5), "slipping": R.randint(-3, 58 if n == 90 else 16), "poor": R.randint(8, 60)}[kind]
            d += timedelta(days=n + late)
            if R.random() < 0.05:
                drug = R.choice(drugs)
claims.append((date(2026, 3, 3), "M-1009", 799001, "insulin glargine", 30, "B1"))
claims.append((date(2026, 5, 6), "M-1012", 799002, "omeprazole", 30, "B1"))
claims.sort(key=lambda c: c[0])


def write(name, head, lines):
    (OUT / name).write_text(head + "\n" + "".join(",".join(map(str, x)) + "\n" for x in lines))


write("claims.csv", "member_id,rx_number,fill_date,drug,days_supply,type", [(m, r, d, g, n, t) for d, m, r, g, n, t in claims])
write("members.csv", "member_id,enrolled_to", members)
write("stays.csv", "member_id,admitted,discharged", stays)

# The client's own report: right for most, wrong in ways that real reports are wrong.
courses, _ = load.load(*[(OUT / f).read_text() for f in ("claims.csv", "members.csv", "stays.csv")], 2026)
report, quota = [], {"hospital": 6, "reversal": 3, "overlap": 3, "fill": 2, "odd": 1}
for c in sorted(courses, key=lambda c: (c.member, c.measure)):
    ours = pdc.to_date(pdc.count(c), TODAY) if pdc.count(c) else 0
    value = ours
    for q in ("reversal", "hospital", "overlap"):
        v = pdc.to_date(pdc.count(c, pdc.Rules().without([q])), TODAY)
        if quota[q] and abs(v - ours) > 1.5:
            value, quota[q] = v, quota[q] - 1
            break
    else:
        good = [f for f in c.fills if not f.reversed]
        if quota["fill"] and c.member > "M-1030" and len(good) > 3:
            quota["fill"] -= 1
            value = pdc.to_date(pdc.count(load.Course(c.member, c.measure, [f for f in good if f is not good[2]], c.end, c.stays)), TODAY)
        elif quota["odd"] and c.member > "M-1040":
            quota["odd"] -= 1
            value = ours - 17.3
    report.append((c.member, c.measure, f"{value:.1f}"))
write("client.csv", "member_id,measure,pdc", report)
