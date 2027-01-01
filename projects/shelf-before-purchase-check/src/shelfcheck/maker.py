"""Invents the three item lists, the relabel list and the answer key.

Nothing that reads or matches lines may import this file: the key is only for the count.
Run `python -m shelfcheck.maker` to write the files again.
"""
import csv
import random
from itertools import product as combos
from pathlib import Path

SEED = 4127
DATA = Path(__file__).parent / "data"
FIRMS = ("ours", "b", "c")
COLUMNS = ("part_number", "description", "unit", "pack_size", "barcode", "price", "on_shelf",
           "used_13_weeks", "sold_last_month")

SIZES4 = ("adult", "child", "infant", "newborn")
SIZES3 = ("adult", "child", "infant")
SIZES2 = ("adult", "child")
YN = ("yes", "no")

# kind: (properties that make variants, typical price per piece in dollars)
KINDS = {
    "simple": ({"size": SIZES4, "length": (4, 7, 14, 25), "latex": YN}, 1.6),
    "nrb": ({"size": SIZES4, "length": (4, 7, 14, 25), "latex": YN}, 2.9),
    "aerosol": ({"size": SIZES4, "latex": YN, "use": YN}, 1.4),
    "venturi": ({"size": SIZES2, "length": (7, 14), "latex": YN}, 3.8),
    "trach": ({"size": SIZES3, "latex": YN, "use": YN, "sterile": YN}, 2.2),
    "cannula": ({"size": SIZES4, "length": (4, 7, 14, 25), "latex": YN, "sterile": YN}, 0.9),
    "highflow": ({"size": SIZES4, "length": (5, 6), "use": YN, "latex": YN}, 18.0),
    "sampling": ({"size": SIZES3, "length": (7, 10, 14), "filter": YN}, 7.5),
    "tubing": ({"length": (4, 7, 14, 25, 50), "latex": YN, "sterile": YN}, 0.8),
    "nebulizer": ({"size": SIZES3, "length": (5, 7), "filter": YN, "use": YN, "connector": (15, 22)}, 2.4),
    "circuit": ({"size": SIZES3, "length": (5, 6, 10), "connector": (15, 22), "filter": YN, "use": YN,
                 "latex": YN}, 9.5),
    "filter": ({"size": SIZES4, "connector": (15, 22), "sterile": YN, "use": YN}, 3.1),
    "mount": ({"size": SIZES3, "connector": (15, 22), "sterile": YN, "latex": YN, "use": YN}, 2.0),
    "bag": ({"size": SIZES4, "filter": YN, "latex": YN, "use": YN}, 21.0),
    "cpap": ({"size": SIZES4, "use": YN, "latex": YN}, 24.0),
    "mouthpiece": ({"size": SIZES2, "use": YN, "filter": YN}, 0.7),
    "elbow": ({"connector": (15, 22), "sterile": YN}, 0.9),
    "yadapter": ({"connector": (15, 22), "sterile": YN}, 1.3),
    "straight": ({"connector": (15, 22), "sterile": YN}, 0.6),
    "suction": ({"length": (6, 10, 12), "sterile": YN, "latex": YN}, 1.7),
    "reservoir": ({"size": SIZES4, "latex": YN}, 2.6),
}

# One habit of typing per firm. Each entry lists the ways that firm writes the same thing.
WORDS = {
    "ours": {
        "simple": ["MASK O2 SIMPLE", "MASK OXYGEN SIMPLE"], "nrb": ["MASK O2 NON-REBREATHER", "MASK O2 NRB"],
        "aerosol": ["MASK AEROSOL"], "venturi": ["MASK VENTURI"], "trach": ["MASK TRACH", "MASK TRACHEOSTOMY"],
        "cannula": ["CANNULA NASAL", "CANNULA NASAL O2"], "highflow": ["CANNULA NASAL HIGH FLOW"],
        "sampling": ["CANNULA CO2 SAMPLING"], "tubing": ["TUBING O2", "TUBING OXYGEN"],
        "nebulizer": ["NEBULIZER KIT"], "circuit": ["CIRCUIT BREATHING"], "filter": ["FILTER BREATHING"],
        "mount": ["CATHETER MOUNT"], "bag": ["RESUSCITATOR BAG"], "cpap": ["MASK CPAP"],
        "mouthpiece": ["MOUTHPIECE"], "elbow": ["ADAPTER ELBOW"], "yadapter": ["ADAPTER Y"],
        "straight": ["ADAPTER STRAIGHT"], "suction": ["TUBING SUCTION"], "reservoir": ["BAG RESERVOIR"],
        "adult": ["ADULT"], "child": ["PEDIATRIC", "PED"], "infant": ["INFANT"], "newborn": ["NEONATE", "NEONATAL"],
        "length": ["{ft}FT", "W/{ft}FT TUBE", "{ft} FT"], "connector": ["{mm}MM", "{mm}MM CONN"],
        "filter_yes": ["W/FILTER", "W/ FILTER"], "filter_no": ["NO FILTER", "W/O FILTER"],
        "sterile_yes": ["STERILE"], "sterile_no": ["NON-STERILE", "NONSTERILE"],
        "latex_yes": ["LATEX FREE", "LATEX-FREE"], "latex_no": ["W/LATEX", "CONTAINS LATEX"],
        "use_yes": ["DISP", "DISPOSABLE"], "use_no": ["REUSABLE"],
        "elongated": ["ELONGATED"], "soft": ["SOFT"], "swivel": ["SWIVEL"], "vented": ["VENTED"],
        "inpack": ["{n}/CS"],
    },
    "b": {
        "simple": ["O2 MSK SMPL", "OXY MASK"], "nrb": ["NRB MSK", "O2 MSK NRB"], "aerosol": ["AERO MSK"],
        "venturi": ["VENTI MSK"], "trach": ["TRCH MSK"], "cannula": ["NC", "NAS CANN"], "highflow": ["HFNC"],
        "sampling": ["ETCO2 NC", "CO2 SMPL NC"], "tubing": ["O2 TBG", "OXY TBG"], "nebulizer": ["NEB KIT"],
        "circuit": ["CIRC", "BRTH CIRC"], "filter": ["BRTH FLTR"], "mount": ["CATH MNT"],
        "bag": ["BVM", "RESUS BAG"], "cpap": ["CPAP MSK"], "mouthpiece": ["MTHPC"], "elbow": ["ELBOW ADPT"],
        "yadapter": ["Y ADPT"], "straight": ["STR ADPT"], "suction": ["SUCT TBG"], "reservoir": ["RSVR BAG"],
        "adult": ["ADLT", "AD"], "child": ["PEDI", "PED", "CHLD"], "infant": ["INF"], "newborn": ["NEO", "NEONAT"],
        "length": ["{m}M", "{ft}'", "{m} M"], "connector": ["{mm}MM", "C{mm}"],
        "filter_yes": ["FLTR", "W/FLTR"], "filter_no": ["NOFLTR", "NO FLTR"],
        "sterile_yes": ["STER"], "sterile_no": ["NS", "NON-STER"],
        "latex_yes": ["LF"], "latex_no": ["LTX"],
        "use_yes": ["SU", "DISP"], "use_no": ["RUSBL", "REUSE"],
        "elongated": ["ELONG"], "soft": ["SFT"], "swivel": ["SWVL"], "vented": ["VNT"],
        "inpack": ["{n}/CS", "CS{n}", "{n}PK"],
    },
    "c": {
        "simple": ["Oxygen mask", "Oxygen mask, simple"], "nrb": ["Non-rebreather mask"],
        "aerosol": ["Aerosol mask"], "venturi": ["Venturi mask"], "trach": ["Trach mask", "Tracheostomy mask"],
        "cannula": ["Nasal cannula"], "highflow": ["High-flow nasal cannula"], "sampling": ["CO2 sampling cannula"],
        "tubing": ["Oxygen tubing"], "nebulizer": ["Nebulizer set", "Nebulizer kit"],
        "circuit": ["Breathing circuit"], "filter": ["Breathing filter"], "mount": ["Catheter mount"],
        "bag": ["Manual resuscitator"], "cpap": ["CPAP mask"], "mouthpiece": ["Mouthpiece"],
        "elbow": ["Elbow connector"], "yadapter": ["Y connector"], "straight": ["Straight connector"],
        "suction": ["Suction tubing"], "reservoir": ["Reservoir bag"],
        "adult": ["adult"], "child": ["child", "pediatric"], "infant": ["infant"], "newborn": ["newborn"],
        "length": ["{ft} ft", "tube {ft} ft", "{ft}' tube", "{ft} foot"], "connector": ["{mm} mm"],
        "filter_yes": ["with filter"], "filter_no": ["without filter", "no filter"],
        "sterile_yes": ["sterile"], "sterile_no": ["non-sterile", "not sterile"],
        "latex_yes": ["latex-free", "no latex", "latex free"], "latex_no": ["contains latex", "latex"],
        "use_yes": ["single use", "disposable"], "use_no": ["reusable"],
        "elongated": ["elongated"], "soft": ["soft"], "swivel": ["swivel"], "vented": ["vented"],
        "inpack": ["case of {n}", "x{n}", "{n} per case"],
    },
}
LEFT_OUT = {"ours": 0.02, "b": 0.06, "c": 0.04}  # chance that a firm leaves one property unwritten
TWIN_WORDS = ("elongated", "soft", "swivel", "vented")


def check_digit(body: str) -> str:
    return str((10 - sum((3, 1)[i % 2] * int(n) for i, n in enumerate(reversed(body)))) % 10)


def barcode(body: str) -> str:
    return body + check_digit(body)


def true_products(rng):
    all_variants = []
    for kind, (props, price) in KINDS.items():
        names = list(props)
        for values in combos(*(props[n] for n in names)):
            all_variants.append({"kind": kind, "price": price, "twin": "", **dict(zip(names, values))})
    rng.shuffle(all_variants)
    picked = all_variants[:565]
    # Versions that differ only in a word the three firms write but no property covers.
    picked += [{**p, "twin": rng.choice(TWIN_WORDS)} for p in picked[:35]]
    rng.shuffle(picked)
    for n, p in enumerate(picked):
        p.update(id=f"P{n:04d}", half=1 + n % 2, case=rng.choice((10, 20, 25, 50, 50, 100)),
                 price=p["price"] * rng.uniform(0.85, 1.2))
    return picked


def describe(rng, firm, p, inpack):
    words = WORDS[firm]
    parts = [rng.choice(words[p["kind"]])]
    for name in ("size", "length", "connector", "filter", "sterile", "latex", "use"):
        if name not in p or rng.random() < LEFT_OUT[firm]:
            continue
        value = p[name]
        if name == "size":
            parts.append(rng.choice(words[value]))
        elif name == "length":
            parts.append(rng.choice(words["length"]).format(ft=value, m=round(value * 0.3048, 1)))
        elif name == "connector":
            parts.append(rng.choice(words["connector"]).format(mm=value))
        else:
            parts.append(rng.choice(words[f"{name}_{value}"]))
    if p["twin"] and rng.random() > 0.15:
        parts.append(rng.choice(words[p["twin"]]))
    if inpack:
        parts.append(rng.choice(words["inpack"]).format(n=inpack))
    text = (", " if firm == "c" else " ").join(parts)
    if rng.random() < 0.012:  # a slip of the finger
        at = rng.randrange(1, len(text) - 1)
        text = text[:at] + text[at + 1:]
    return text


def part_number(rng, firm, taken):
    while True:
        n = {"ours": lambda: f"{rng.randrange(30000000, 30099999)}",
             "b": lambda: f"B-{rng.randrange(10000, 99999)}",
             "c": lambda: f"{rng.randrange(10, 99)}-{rng.randrange(1000, 9999)}C"}[firm]()
        if n not in taken:
            taken.add(n)
            return n


def make():
    rng = random.Random(SEED)
    products = true_products(rng)
    lists = {f: [] for f in FIRMS}
    relabel, key, taken = [], [], set()
    for i, p in enumerate(products):
        firms = FIRMS if i % 3 == 0 else rng.sample(FIRMS, 2) if i % 3 == 1 else rng.sample(FIRMS, 1)
        piece_code = barcode(f"299{i:04d}{rng.randrange(100000):05d}")
        case_code = barcode("1" + piece_code[:-1])
        used_base = rng.lognormvariate(7.3, 0.9)  # pieces in 13 weeks, across the group
        for firm in FIRMS:
            if firm not in firms:
                continue
            in_cases = firm == "b" or (firm == "c" and rng.random() < 0.5)
            size = p["case"]
            if in_cases and rng.random() < 0.07:
                size = rng.choice([s for s in (10, 20, 25, 50, 100) if s != p["case"]])
            price_piece = p["price"] * rng.uniform(0.9, 1.15)
            used = max(1, round(used_base * rng.uniform(0.3, 1.4)))
            weeks_on_shelf = rng.choice((0, 2, 4, 6, 8, 10, 14, 20, 30)) * rng.uniform(0.8, 1.2)
            shelf = round(used * weeks_on_shelf / 13)
            unit, pack, inpack = "EA", "", None
            if in_cases:
                unit = rng.choice(("CS", "CS", "CS", f"CS/{size}")) if firm == "b" else rng.choice(("BX", "CS"))
                used, shelf = max(1, round(used / size)), round(shelf / size)
                stated_in_unit = "/" in unit
                roll = rng.random()
                if roll < 0.05:
                    pass  # the size stands nowhere
                else:
                    if roll < (0.75 if firm == "b" else 0.9):
                        pack = str(size)
                    if roll > (0.55 if firm == "b" else 0.8) or (not pack and not stated_in_unit):
                        inpack = size
                if pack and rng.random() < 0.02:
                    pack, inpack = str(rng.choice([s for s in (10, 20, 25, 50, 100) if s != size])), size
            price = price_piece * (size if in_cases else 1)
            if not in_cases and rng.random() < 0.006:
                # Typed as single pieces, but counted and priced by the case.
                price, used, shelf = price * size, max(1, round(used / size)), round(shelf / size)
            code = ""
            if rng.random() < 0.62:
                code = case_code if in_cases else piece_code
                if in_cases and rng.random() < 0.3:
                    code = piece_code
            number = part_number(rng, firm, taken)
            if firm == "b" and code and rng.random() < 0.13:
                own = barcode(f"299{9000 + len(relabel):04d}{rng.randrange(100000):05d}")
                relabel.append({"firm": firm, "old_barcode": code, "new_barcode": own})
                code = own
            if code and rng.random() < 0.015:
                code = code[:-1] + str((int(code[-1]) + rng.randrange(1, 10)) % 10)
            if code and rng.random() < 0.006:
                other = (i + 2) % len(products)  # the barcode of another product, typed in by mistake
                code = barcode(f"299{other:04d}{rng.randrange(100000):05d}") if not lists[firm] else \
                    rng.choice([r["barcode"] for r in lists[firm] if r["barcode"]] or [code])
            lists[firm].append(dict(zip(COLUMNS, (
                number, describe(rng, firm, p, inpack), unit, pack, code, f"{price:.2f}", str(shelf), str(used),
                str(round(used * rng.uniform(0.22, 0.44)))))))
            key.append({"firm": firm, "part_number": number, "product": p["id"], "half": str(p["half"])})
    for rows in lists.values():
        rng.shuffle(rows)
    key.sort(key=lambda r: (r["firm"], r["part_number"]))
    return {**{f"list_{f}": rows for f, rows in lists.items()}, "relabel": relabel, "answer_key": key}


def write(folder: Path = DATA) -> None:
    folder.mkdir(exist_ok=True)
    for name, rows in make().items():
        with open(folder / f"{name}.csv", "w", newline="") as f:
            out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            out.writeheader()
            out.writerows(rows)


if __name__ == "__main__":
    write()
