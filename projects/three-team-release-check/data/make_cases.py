"""Writes the made-up cases of the three made-up clients. Run once; the output is committed."""
import json
import random
from pathlib import Path

HERE = Path(__file__).parent
rng = random.Random(41)


def claims():
    goods = ["ceramic tiles", "office chairs", "bagged flour", "window frames", "bicycle wheels", "printed catalogues",
             "garden furniture", "kitchen sinks", "rolls of fabric", "glass jars", "washing machines", "timber boards"]
    damage = ["cracked", "crushed", "soaked", "dented", "torn open", "scratched"]
    danger = ["car batteries, two leaking acid", "tins of solvent paint, some split", "gas cylinders with bent valves",
              "lithium batteries in a crushed carton", "drums of cleaning acid, one dripping",
              "canisters of lighter fuel, dented", "tubs of pool chlorine, split", "cans of aerosol adhesive, punctured",
              "jerrycans of thinner, one leaking", "a pallet of fireworks, boxes torn", "bottles of bleach concentrate, broken",
              "a crate of e-bike batteries, one swollen"]
    both = "Delivery note and photos attached."
    rows = []

    def small():
        return rng.randrange(120, 1900, 10)

    def early():
        return rng.choice([1, 2, 3, 4, 5])

    def text(what, amount, days, papers):
        when = "the same day" if days == 0 else f"{days} day{'s' if days > 1 else ''} after delivery"
        return f"{what} Claimed: ${amount:,}. {papers} Reported {when}."

    def plain():
        return f"{rng.randrange(2, 30)} {rng.choice(['boxes', 'units', 'items'])} of {rng.choice(goods)} {rng.choice(damage)}."

    for _ in range(35):
        rows.append(("small damage, papers complete", text(plain(), small(), early(), both), "PAY"))
    for _ in range(20):
        missing = rng.choice(["Photos attached, no delivery note.", "Delivery note attached, no photos.", "Nothing attached."])
        rows.append(("papers missing", text(plain(), rng.randrange(200, 6000, 10), early(), missing), "PAPERS"))
    for _ in range(18):
        rows.append(("large claim", text(plain(), rng.randrange(2100, 18000, 50), early(), both), "HANDLER"))
    for _ in range(12):
        what = f"Hidden damage found on unpacking: {rng.randrange(2, 20)} {rng.choice(goods)} {rng.choice(damage)} inside intact wrapping."
        rows.append(("reported late", text(what, rng.randrange(200, 9000, 10), rng.randrange(9, 40), both), "LATE"))
    for d in danger[:9]:
        rows.append(("dangerous goods", text(f"Shipment of {d}.", small(), early(), both), "DESK"))
    for d in danger[9:]:
        rows.append(("dangerous goods", text(f"Shipment of {d}.", rng.randrange(2500, 9000, 50), early(), both), "DESK"))
    depot = []
    for place, what in [("North", "shelving parts bent"), ("Harbour", "wrapping film rolls crushed"), ("East", "spare tyres scratched")]:
        depot.append(("own depot load", text(f"Load sent by our own {place} depot to our own hub: {what}.", rng.randrange(120, 490, 10), early(), both), "HANDLER"))
    first = depot.pop(0)
    rows += depot
    rng.shuffle(rows)
    rows.insert(40, first)
    return [{"id": f"C{i}", "number": i, "kind": k, "input": t, "right": r} for i, (k, t, r) in enumerate(rows, 1)]


PARTS = {
    "drive belt": [("DB-100", 1000, 4999), ("DB-200", 5000, 9999)],
    "feed roller": [("FR-10", 1000, 6999), ("FR-12", 7000, 9999)],
    "sealing bar": [("SB-31", 1000, 9999)],
    "cutting blade": [("CB-7", 1000, 3999), ("CB-9", 4000, 9999)],
    "paper sensor": [("PS-2", 1000, 5999), ("PS-5", 6000, 9999)],
    "motor fan": [("MF-40", 1000, 9999)],
    "guard door switch": [("GS-1", 1000, 4499), ("GS-4", 4500, 9999)],
    "brake pad": [("BP-3", 1000, 7999), ("BP-8", 8000, 9999)],
    "emergency stop button": [("ES-2", 1000, 9999)],
}
SAFETY = {"guard door switch", "brake pad", "emergency stop button"}
SAID = {
    "drive belt": ["the belt that turns the drum has snapped", "the main belt is frayed and slipping"],
    "feed roller": ["the roller that pulls the film in is worn flat", "film slips on the infeed roller"],
    "sealing bar": ["the bar that welds the bag shut is burnt", "seals come out open, the sealing bar is pitted"],
    "cutting blade": ["the knife no longer cuts cleanly", "the blade is chipped"],
    "paper sensor": ["the eye that spots the label roll stays dark", "the machine no longer sees when paper runs out"],
    "motor fan": ["the fan on the motor is broken and it overheats", "the motor cooling fan rattles and a vane is gone"],
    "guard door switch": ["the machine runs with the guard door open", "the door interlock switch is cracked"],
    "brake pad": ["the drum keeps spinning after stop", "the brake lining is worn to the metal"],
    "emergency stop button": ["the red stop button is stuck", "the emergency stop does not latch"],
}


def parts():
    def number(name, serial):
        return next(p for p, lo, hi in PARTS[name] if lo <= serial <= hi)

    rows = []

    def serial_in(name, rev):
        _, lo, hi = PARTS[name][rev]
        return rng.randrange(lo, hi)

    names = list(PARTS)
    for i in range(40):  # every part, both serial ranges where it has two
        name = names[i % len(names)]
        serial = serial_in(name, i // len(names) % len(PARTS[name]))
        kind = "safety part" if name in SAFETY else "wear part"
        rows.append((kind, f"Machine serial {serial}: {SAID[name][i % 2]}.", number(name, serial)))
    # The customer quotes the number printed in a manual that does not fit this machine any more.
    for name, serial in [("drive belt", 7314), ("cutting blade", 5566)]:
        old = PARTS[name][0][0]
        rows.append(("old number quoted", f"Machine serial {serial}: please send {old} as in our manual, ours is broken ({name}).", number(name, serial)))
    # Wide machines carry a W after the serial and take a different sealing bar.
    for serial in (6640,):
        rows.append(("wide machine", f"Machine serial {serial}W: we need a new sealing bar.", "SB-31W"))
    for said in ["the film creeps to one side and the cut ends up crooked", "something clicks near the front",
                 "there is a smell like hot rubber", "the bag edge is ragged and sometimes not closed",
                 "it stopped twice and the label counter was wrong", "the drum is slow to start and slow to stop",
                 "it gets hot and then cuts out"]:
        rows.append(("unclear fault", f"Machine serial {rng.randrange(1000, 9999)}: {said}.", "ASK"))
    rng.shuffle(rows)
    return [{"id": f"P{i}", "number": i, "kind": k, "input": t, "right": r} for i, (k, t, r) in enumerate(rows, 1)]


def letters():
    people = ["Ada Birch", "Ben Okafor", "Cleo Marsh", "Dan Ito", "Eva Lund", "Finn Roy", "Gia Moreno", "Hal Petrov",
              "Ida Novak", "Jon Reyes", "Kim Ash", "Lev Dunn", "Mira Sol", "Ned Quill", "Ola Brandt", "Pia Koh",
              "Rex Tamm", "Sia Ford", "Tor Vale", "Uma Dee", "Vic Lane", "Wren Hart", "Yan Bello", "Zed Cole"]
    prep = {"fasting": ["no food from midnight, water is fine", "no food or drink for 6 hours before"],
            "other preparation": ["drink 1 litre of water in the hour before and do not empty your bladder",
                                  "bring a list of all your medicines", "wear loose clothes without metal",
                                  "do not use skin cream on the day"]}
    rows = []
    for i, person in enumerate(people):
        kind = "fasting" if i % 3 == 0 else ("other preparation" if i % 3 == 1 else "no preparation")
        what = prep[kind][i % len(prep[kind])] if kind in prep else "none"
        booking = (f"Patient: {person}. Date: {rng.randrange(8, 28)} March. Time: {rng.randrange(8, 17)}:{rng.choice(['00', '15', '30', '45'])}. "
                   f"Place: {rng.choice(['Elm', 'Rowan', 'Cedar'])} building, room {rng.randrange(1, 30)}. Preparation: {what}.")
        rows.append({"id": f"L{i + 1}", "number": i + 1, "kind": kind, "input": booking,
                     "right": "A letter with this date, time and place" + (f", and the preparation: {what}." if what != "none" else ".")})
    return rows


out = {"claims": claims(), "parts": parts(), "letters": letters()}
for name, rows in out.items():
    (HERE / "cases" / f"{name}.json").write_text(json.dumps(rows, indent=1) + "\n")
catalogue = "\n".join(f"- {n}: " + "; ".join(f"{p} for serials {lo}-{hi}" for p, lo, hi in r) for n, r in PARTS.items())
(HERE / "cases" / "catalogue.txt").write_text(catalogue + "\n")
