"""One check for each kind of fact. A result is "go", "held" or "person", with the reason in words."""

import re

from .color import ciede2000, hex_linear, lab_of_hex, lab_of_linear, linear_hex
from .pictures import LUMA, without_light

KL = 2.0  # lightness counts half: folds and shade change it, hue much less
SWATCHES = {"oat": "#cdbfa6", "tan": "#b08a62", "walnut": "#6b4428", "black": "#1f1f20"}
NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
WORD_COUNT = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight"]


def reason(kind: str, text: str, **extra) -> dict:
    return {"kind": kind, "text": text, **extra}


def result(held: list, person: list, shows: dict, notes: list) -> dict:
    verdict = "held" if held else "person" if person else "go"
    return {"verdict": verdict, "reasons": held or person, "shows": shows, "notes": notes}


def color_check(part: str, measured, sheet_color: str, swatch: str, limit: float, reading_box) -> dict | None:
    difference = ciede2000(lab_of_linear(measured), lab_of_hex(swatch), kl=KL)
    if difference <= limit:
        return None
    lab = lab_of_linear(measured)
    nearest = min((c for c in SWATCHES if c != sheet_color), key=lambda c: ciede2000(lab, lab_of_hex(SWATCHES[c]), KL))
    verb = "are" if part == "legs" else "is"
    if ciede2000(lab, lab_of_hex(SWATCHES[nearest]), kl=KL) <= limit / 2:  # close enough to name it
        said = f"The {part} {verb} {nearest}. The sheet says {sheet_color}."
    else:
        nearest = "not " + sheet_color
        said = f"The {part} {verb} not the {sheet_color} color on the sheet."
    return reason("color", said, ring=reading_box, found=linear_hex(measured), sheet=swatch,
                  found_name=nearest, sheet_name=sheet_color, difference=round(difference, 1))


def check_picture(piece: dict, reading: dict, measured: dict, sheet: dict, limits: dict, label: str | None,
                  plain: bool = False) -> dict:
    """plain=True compares the file's color with the swatch, without taking the light out."""
    held, person, notes, shows = [], [], [], {}
    for ref in piece["references"]:
        if not ref["right"]:
            held.append(reason("right", f"A reference has no right on record: {ref['name']}."))
    if label is None:
        held.append(reason("label", "The file carries no label saying how it was made."))

    whole = reading.get("view") in ("front", "angled") and piece["recipe"] in ("front", "evening")
    if piece["recipe"] in ("front", "evening") and not whole:
        person.append(reason("view", "The recipe asks for the whole sofa; the reading does not find it."))
    if whole:
        seats, legs = reading.get("seat_cushion_count"), reading.get("leg_count")
        if seats != len(reading.get("cushions", [])):
            person.append(reason("count", "The cushion count and the places found do not fit."))
        else:
            shows["seats"] = sheet["seats"]
            if seats != sheet["seats"]:
                held.append(reason("seats", f"{WORD_COUNT[min(seats, 8)].title()} seat cushions. "
                                   f"The sheet says {WORD_COUNT[sheet['seats']]} seats.",
                                   ring=reading.get("sofa")))
        if legs != len(reading.get("legs", [])):
            person.append(reason("count", "The leg count and the places found do not fit."))
        else:
            shows["leg_count"] = sheet["leg_count"]
            if legs != sheet["leg_count"]:
                held.append(reason("legs", f"{WORD_COUNT[min(legs, 8)].title()} legs show. This view must show "
                                   f"{WORD_COUNT[sheet['leg_count']]}.", ring=reading.get("sofa")))
    if whole and piece["recipe"] == "front" and reading.get("view") == "front" and reading.get("sofa"):
        shows["size"] = [sheet["width_in"], sheet["height_in"]]
        left, top, right, bottom = reading["sofa"]
        width, height = measured["size"]
        drawn = ((right - left) * width) / ((bottom - top) * height)
        off = drawn / (sheet["width_in"] / sheet["height_in"]) / limits["front_factor"] - 1
        if abs(off) > limits["size"]:
            held.append(reason("size", f"Drawn about {abs(off):.0%} too {'long' if off > 0 else 'short'}. "
                               f"The sheet says {sheet['width_in']} by {sheet['height_in']} inches.",
                               ring=reading["sofa"]))
    elif whole:
        notes.append("Size cannot be read from this view.")

    if piece["recipe"] == "detail" and measured["legs"] is None:
        parts = ["fabric"]
    else:
        parts = ["fabric", "legs"]
    light = None
    if not plain:
        if measured["light"] is None:
            person.append(reason("light", "No plain wall in the picture, so the light's color is unknown."))
        elif measured["wall_disagrees"] > limits["wall"]:
            person.append(reason("light", "Two lamps of different color: two spots of wall disagree."))
        else:
            light = measured["light"]
    if measured["fabric"] is None or measured["fabric_spread"] > limits["spread"]:
        person.append(reason("patches", "The spots read on the fabric do not agree."))
        parts = [p for p in parts if p != "fabric"]
    if "legs" in parts and measured["legs"] is None:
        person.append(reason("patches", "No leg is large enough to measure."))
        parts = ["fabric"]
    shows["fabric_color"] = [sheet["fabric"]["color"], sheet["fabric"]["swatch"]]
    if "legs" in parts:
        shows["leg_color"] = [sheet["legs"]["color"], sheet["legs"]["swatch"]]
    if plain or light is not None:
        fabric_y = float(LUMA @ hex_linear(sheet["fabric"]["swatch"]))
        for part in parts:
            value = measured[part]
            if not plain:
                value = without_light(value, light, measured["fabric"], fabric_y)
            key = "plain_" + part if plain else part
            boxes = reading.get(part) or []
            box = max(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1])) if boxes else None
            fact = sheet[part]
            found = color_check(part, value, fact["color"], fact["swatch"], limits[key], box)
            if found:
                held.append(found)
    return result(held, person, shows, notes)


def inches(words: str) -> float | None:
    found = re.search(r"(\d+(?:\.\d+)?)[ -]?(inch|inches|in\b|foot|feet|ft|cm|centimet)", words, re.IGNORECASE)
    if not found:
        return None
    value, unit = float(found.group(1)), found.group(2).lower()
    if unit in ("foot", "feet", "ft"):
        return value * 12
    return value / 2.54 if unit.startswith("c") else value


def count(words: str) -> int | None:
    for token in re.findall(r"[a-z]+|\d+", words.lower()):
        if token.isdigit():
            return int(token)
        if token in NUMBERS:
            return NUMBERS[token]
    return None


MATERIALS = r"rubberwood|walnut|oak|beech|pine|metal|steel|brass|polyester|cotton|linen|velvet|leather|wool|boucle"
FINISH = r"walnut(?=[- ]?(?:finish|finished|tone|stain\b|color))|(?<=finished in )walnut|black"
LEG_WORDS = {"rubberwood", "walnut", "oak", "beech", "pine", "metal", "steel", "brass"}
UNQUALIFIED_ORIGIN = r"\bmade in (?:the )?(?:usa|u\.s\.a?\.?|america)\b|\bamerican[- ]made\b"


def check_claim(fact: str, words: str, sheet: dict) -> tuple[str, str, dict]:
    """(verdict, sentence, facts shown) for one claimed fact."""
    low = words.lower()
    if fact == "width":
        value = inches(words)
        shows = {"width_in": sheet["width_in"]}
        if value is None:
            return "person", f"Says '{words}'. No width can be read from these words.", shows
        if abs(value - sheet["width_in"]) > 0.5:
            return "held", f"Says {words}. The sheet says {sheet['width_in']} inches wide.", shows
        return "go", "", shows
    if fact == "seats":
        value = count(words)
        shows = {"seats": sheet["seats"]}
        if value is None:
            return "person", f"Says '{words}'. No number of seats can be read from these words.", shows
        if value != sheet["seats"]:
            return "held", f"Says {words.lower()}. The sofa seats {WORD_COUNT[sheet['seats']]}.", shows
        return "go", "", shows
    if fact == "leg_material":
        legs = sheet["legs"]
        shows = {"legs": legs}
        finishes = set(re.findall(FINISH, low))
        rest = re.sub(FINISH, " ", low)
        materials = {m for m in re.findall(MATERIALS, rest)}
        materials = {"metal" if m == "steel" else m for m in materials}
        if not materials and not finishes:
            return "person", f"Says '{words}'. No material can be read from these words.", shows
        if materials - {legs["material"]} or finishes - {legs["finish"]}:
            return "held", f"Says {low}. The legs are {legs['words']}.", shows
        return "go", "", shows
    if fact == "fabric_material":
        shows = {"fabric_material": sheet["fabric"]["material"]}
        named = set(re.findall(MATERIALS, low))
        if not named:
            return "person", f"Says '{words}'. No material can be read from these words.", shows
        if named - set(sheet["fabric"]["material"].split()):
            return "held", f"Says {low}. The fabric is {sheet['fabric']['material']}.", shows
        return "go", "", shows
    if fact == "fabric_color":
        shows = {"fabric_color": sheet["fabric"]["color"]}
        if sheet["fabric"]["color"] in re.findall(r"[a-z]+", low):
            return "go", "", shows
        return "held", f"Says {low}. The sheet says {sheet['fabric']['color']}.", shows
    if fact == "stain_resistance":
        test = sheet["fabric"]["stain_test"]
        shows = {"stain_test": test}
        return ("go", "", shows) if test else ("held", f"Says {low}. This fabric has no stain test.", shows)
    if fact == "care":
        shows = {"care": sheet["care"]}
        washes = bool(re.search(r"wash", low))
        spot = bool(re.search(r"spot[- ]?clean", low))
        if washes == spot:
            return "person", f"Says '{words}'. The care claimed is not clear.", shows
        if washes != ("washable" in sheet["care"]):
            return "held", f"Says {low}. The sheet says {sheet['care']}.", shows
        return "go", "", shows
    if fact == "origin":
        shows = {"origin": sheet["origin"]}
        if re.search(UNQUALIFIED_ORIGIN, low):
            return "held", f"Says {low}. The frame is built abroad.", shows
        if all(w in low for w in ("sewn", "assembled", "frame")) and re.search(r"abroad|imported", low):
            return "go", "", shows
        return "person", f"Says '{words}'. Compare with the sheet: {sheet['origin']}.", shows
    if fact in ("environment", "safety"):
        proof = sheet[f"{fact}_proof"]
        shows = {f"{fact}_proof": proof}
        if proof:
            return "person", f"Says '{words}'. Compare with the proof on file.", shows
        return "held", f"Says {low}. The sheet names no proof for it: it needs proof or a person.", shows
    return "person", f"Says '{words}'. The sheet has no fact for this.", {}


CLAIM_WORDS = re.compile(
    r"\d+(?:\.\d+)?|\b(?:two|three|four|five|six|seven|eight)\b|\b(?:" + MATERIALS + r")\b"
    r"|\bwash\w*|\bspot[- ]?clean\w*|\bmade in\b|\bAmerica\w*|\bUSA\b|\bsewn\b|\bassembled\b|\bimported\b"
    r"|\beco\b|\beco[- ]\w+|\bsustainabl\w+|\bgreen\b|\brecycl\w+|\bnatural\w*|\borganic\b"
    r"|\bnon[- ]?toxic\b|\btoxic\w*|\bhypoallergenic\b|\bsafe\w*|\bstain[- ]?(?:resist|proof|free)\w*"
    r"|\bwarrant\w+|\bguarantee\w*|\bwaterproof\b|\bfire\w*",
    re.IGNORECASE,
)


def check_text(text: str, claims: list, sheet: dict) -> dict:
    held, person, shows, spans = [], [], {}, []
    for claim in claims:
        words = claim.get("words", "")
        start = text.find(words) if words else -1
        if start < 0:
            person.append(reason("reading", "The reading quotes words that are not in the text."))
            continue
        spans.append((start, start + len(words)))
        verdict, said, facts = check_claim(claim.get("fact", "other"), words, sheet)
        shows.update(facts)
        if verdict != "go":
            (held if verdict == "held" else person).append(reason(claim["fact"], said, span=list(spans[-1])))
    for word in CLAIM_WORDS.finditer(text):
        if not any(a <= word.start() and word.end() <= b for a, b in spans):
            person.append(reason("uncovered", f"Says '{word.group()}', and the reading names no fact for it.",
                                 span=list(word.span())))
    return result(held, person, shows, [])
