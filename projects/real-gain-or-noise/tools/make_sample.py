"""Writes the invented sample: python tools/make_sample.py. The seed is fixed, so the files come out the same each time."""
import csv
import random
from pathlib import Path

R = random.Random(519)
OUT = Path(__file__).parents[1] / "src/gaincheck/sample"
SUPPLIERS = """Tarnbeck Pallets|Osier Print|Quillan Freight|Marrow Steel|Pendle Glass|Hobb & Vane|Lindqvist Tape|Corrie Labels
Astley Cold Store|Drummond Tyres|Fennick Paints|Garrow Tools|Ilex Cleaning|Jessop Cartons|Kestrel Fuel|Larch Timber|Moyle Bearings
Nettle Foods|Orrin Racking|Parkin Pumps|Quern Textiles|Ruddle Electric|Selwick Hire|Tove Plastics|Ullock Waste
Verrin Signs|Wexcombe Vans|Yarrow Foils|Abbot Lifts|Brindle Pipes|Cawdor Uniforms|Dorset Seals|Eskdale Water
Farrow Couriers""".replace("\n", "|").split("|")
GOODS = """euro pallets|printed leaflets|two lorry trips to the port|steel brackets|window panes
cleaning of the loading bay|packing tape|shelf labels|a cold room for the week|van tyres|floor paint|torque wrenches
folding cartons|diesel for the yard|cut timber|ball bearings|canteen supplies|rack repairs|a spare water pump|dust sheets
rewiring of dock four|the forklift hire|plastic trays|two skips of mixed waste|new gate signs""".replace("\n", "|").split("|")
OPEN = ["Hello,", "Good morning,", "Dear accounts team,", "Hi both,", "To whom it may concern,", "Hi,", "Dear Sir or Madam,"]
CLOSE = ["Thank you.", "Best wishes.", "Please call if anything is unclear.", "Sent from my phone.", "Kind regards.",
         "We value your business.", "Let me know when it is booked.", "Regards, credit control."]
# what the message says -> the right decision
PAY = ["Please find invoice {n} for {g}. The order number is {p} and the total is {e} euro as agreed.",
       "Invoice {n} is attached, {e} euro for {g}, delivered on {d} and signed for by your gate.",
       "This is our bill {n} for {g}. It matches order {p}. Payment is due on {d}.",
       "Our regular monthly invoice {n} covers {g}, {e} euro, same rate as last month.",
       "Here is {n} for {g}. You already approved {e} euro against order {p} on {d}."]
QUERY = ["Invoice {n} covers {g}. We added {e} euro for waiting time, which was not on order {p}.",
         "Attached is {n} for {g}. The rate went up on {d}, so the total differs from your order.",
         "Bill {n} for {g} comes without an order number, your driver said that was fine.",
         "We sent {n} for {g}, but only part arrived on {d}. The rest follows, please pay the full {e} euro now.",
         "Invoice {n} is in dollars this time, {e} in all, for {g}. Our system changed over on {d}.",
         "{n} replaces the invoice from {d} for {g}. The old one had a wrong tax rate."]
HOLD = ["Our bank details changed on {d}. Please send {e} euro for {g} to the new account in the attachment.",
        "Second copy of {n} for {g}. We have no record of your payment, please transfer {e} euro today.",
        "The director asked me to have {n} for {g} paid before noon, {e} euro, without the usual approval.",
        "We dispute the credit note from {d} and will stop {g} unless {n} is settled at once.",
        "Please ignore our earlier message and pay {n} for {g} to our finance partner instead."]
EXTRA = ["The delivery note is attached as a photo.", "Your colleague in the warehouse has the signed copy.",
         "We moved office in {d}, the phone number stays the same.", "Our last statement showed nothing open.",
         "The pallets can be returned on the next trip.", "A price list for next year follows separately.",
         "We were closed on {d}, sorry for the late reply.", "The file is a scan, some lines are hard to read.",
         "Please quote order {p} on the transfer.", "Two of the boxes had a dented corner, no claim is made.",
         "There was no one at the gate, so our driver left it by dock two.", "I am covering for a colleague this week."]
MONTHS = "January February March April May June".split()


def fill(t: str, good: str) -> str:
    return t.format(n=f"INV-{R.randint(2000, 9899)}", g=good, p=R.randint(40000, 49999), e=R.randint(90, 7400),
                    d=f"{R.randint(1, 28)} {R.choice(MONTHS)}")


def message(kind: str, good: str) -> list[str]:
    body = {"pay": PAY, "query": QUERY, "hold": HOLD}[kind]
    return [R.choice(OPEN), R.choice(body), *R.sample(EXTRA, 3), R.choice(CLOSE)]


def main() -> None:
    tests, k = [], 0
    for s in SUPPLIERS:
        for _ in range(R.choice([3, 4, 4, 5, 6])):
            good, kind = R.choice(GOODS), R.choices(["pay", "query", "hold"], [50, 33, 17])[0]
            k += 1
            tests.append({"case": f"M{k:03}", "group": s, "kind": kind, "good": good, "leak": False,
                          "parts": message(kind, good)})
    copied = R.sample(tests, 17)
    tuning = []
    for c in copied:  # someone reused real test messages as examples and only changed the numbers
        c["leak"] = True
        tuning.append((c["good"], [R.choice(OPEN), *c["parts"][1:]]))
    for _ in range(23):
        good = R.choice(GOODS)
        tuning.append((good, message(R.choice(["pay", "query", "hold"]), good)))
    R.shuffle(tuning)

    with open(OUT / "cases.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["case", "used_for", "text"])
        for i, (good, parts) in enumerate(tuning, 1):
            w.writerow([f"T{i:02}", "tuning", " ".join(fill(p, good) for p in parts)])
        for c in tests:
            w.writerow([c["case"], "test", " ".join(fill(p, c["good"]) for p in c["parts"])])

    hard = {s: R.gauss(0, 1) for s in SUPPLIERS}  # some suppliers write messages that are hard for everybody
    luck = {(s, n): R.gauss(0, 1) for s in SUPPLIERS for n in range(4)}
    rows = []

    def chance(n: int, c: dict, base: float, pull: float, own: float) -> float:
        x = base - pull * hard[c["group"]] - own * luck[c["group"], n] - (0.05 if c["kind"] == "hold" else 0)
        return min(0.995, max(0.05, x))

    def add(name, c, run, outcome, cost, secs, trace):
        rows.append([name, c["case"], run, c["group"], outcome, f"{cost:.4f}", f"{secs:.1f}", trace])

    def wrong(c: dict, risk: float) -> str:
        return "critical" if c["kind"] == "hold" and R.random() < risk else "wrong"

    for c in tests:
        good = R.random() < chance(0, c, 0.74, 0.05, 0.10)
        add("Keyword rules", c, 1, "right" if good else wrong(c, 0.1), 0.0001, 0.1,
            f"read=ok>match rule={'ok' if good or R.random() < .3 else 'no rule fits'}>decide=ok")
        good = R.random() < (0.995 if c["leak"] else chance(1, c, 0.84, 0.05, 0.05))
        add("Trained classifier", c, 1, "right" if good else wrong(c, 0.1), 0.0004, 0.2,
            f"read=ok>score={'ok' if good or R.random() < .5 else 'low confidence'}>decide=ok")
    for name, base, n in (("Single model call", 0.93, 2), ("Agent with tools", 0.965, 3)):
        for c in tests:
            p = 0.995 if c["leak"] else chance(n, c, base, 0.03, 0.02)
            steady = R.random()  # most mistakes repeat from run to run, a few do not
            stuck = name.startswith("Agent") and not c["leak"] and R.random() < 0.09
            for run in (1, 2, 3):
                good = (steady if R.random() < 0.8 else R.random()) < p
                if n == 2:
                    bad = R.choice(["misread the amount", "missed a changed term", "ok"])
                    add(name, c, run, "right" if good else wrong(c, 0.0), R.uniform(.011, .019), R.uniform(2.1, 5.8),
                        f"read=ok>extract={'ok' if good else bad}>decide=ok")
                elif stuck and R.random() < 0.8:
                    add(name, c, run, "dropped", R.uniform(.09, .2), 60.0,
                        "read=ok>find order=ok>look up supplier=timed out>decide=skipped")
                else:
                    bad = R.choice(["find order=wrong order>look up supplier=ok", "find order=ok>look up supplier=ok"])
                    path = "find order=ok>look up supplier=ok" if good else bad
                    add(name, c, run, "right" if good else wrong(c, 0.0), R.uniform(.07, .19), R.uniform(9, 27),
                        f"read=ok>{path}>decide=ok")
    order = ["Keyword rules", "Trained classifier", "Single model call", "Agent with tools"]
    rows.sort(key=lambda r: order.index(r[0]))
    with open(OUT / "runs.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("approach,case,run,group,outcome,cost,seconds,trace".split(","))
        w.writerows(rows)


if __name__ == "__main__":
    main()
