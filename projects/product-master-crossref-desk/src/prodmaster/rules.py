import re

MANUFACTURERS = {"brasswell": "Brasswell", "northpipe": "Northpipe", "aquaforge": "Aquaforge",
                 "copperline": "Copperline", "hydrovane": "Hydrovane", "calder": "Calder"}

# category: (keyword pattern, fields required before publishing)
TAXONOMY = {
    "Plumbing > Valves > Ball valves": (r"\bBALL (VALVE|VLV)\b|\bBV\b", ("size", "material", "connection")),
    "Plumbing > Valves > Pressure reducing valves": (r"PRESSURE REDUCING", ("size", "material", "connection")),
    "Waterworks > Valves > Gate valves": (r"\bGATE VALVE\b|\bGV\b", ("size", "material", "connection")),
    "Waterworks > Pipe > PVC pressure pipe": (r"\bPIPE\b.*\bPVC\b|\bPVC\b.*\bPIPE\b", ("size", "material", "rating")),
    "Plumbing > Fittings > Elbows": (r"\bELBOW\b|\bELL\b", ("size", "material", "connection")),
    "Plumbing > Fittings > Unions": (r"\bUNION\b", ("size", "connection")),
    "Plumbing > Water heaters > Tank water heaters": (r"WATER HEATER|WTR HTR|\bWH\b", ("capacity", "fuel")),
    "HVAC > Cooling > Condensing units": (r"CONDENSER|COND UNIT", ("capacity",)),
    "Plumbing > Supplies > Thread seal tape": (r"THREAD SEAL|SEAL TAPE", ("size",)),
}

FIELDS = {
    "material": {r"\bBRASS\b|\bBRS\b": "Brass", r"\bPVC\b": "PVC", r"\bCOPPER\b|\bCU\b": "Copper",
                 r"DUCTILE IRON|\bDI\b": "Ductile iron", r"\bPTFE\b": "PTFE"},
    "connection": {r"\bFIP\b|FEMALE THREAD|THREADED": "Female thread", r"\bSWEAT\b|SOLDER|\bCXC\b": "Sweat",
                   r"\bMJ\b|MECHANICAL JOINT": "Mechanical joint", r"PLAIN END|\bPE\b": "Plain end"},
    "rating": {r"600\s?WOG": "600 WOG", r"SCH\s?40|\bS40\b": "Schedule 40", r"250 PSI": "250 PSI"},
    "fuel": {r"NATURAL GAS|NAT GAS|\bGAS\b|\bNAT\b": "Natural gas", r"ELECTRIC|\bELEC\b": "Electric"},
}


def manufacturer(name: str) -> str:
    key = re.sub(r"[^a-z]", "", name.lower())
    return next((v for k, v in MANUFACTURERS.items() if key.startswith(k)), name.strip().title())


def part_key(mpn: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", mpn.upper())


def upc_valid(upc: str) -> bool:
    if not re.fullmatch(r"\d{12}", upc):
        return False
    digits = [int(c) for c in upc]
    return (3 * sum(digits[:11:2]) + sum(digits[1:11:2]) + digits[11]) % 10 == 0


def attributes(description: str) -> dict[str, str]:
    text = description.upper()
    out = {}
    for field, patterns in FIELDS.items():
        hit = next((value for pattern, value in patterns.items() if re.search(pattern, text)), None)
        if hit:
            out[field] = hit
    capacity = re.search(r"(\d+)\s?(GALLON|GAL|TON)\b", text)
    if capacity:
        out["capacity"] = f"{capacity[1]} {'ton' if capacity[2] == 'TON' else 'gal'}"
    size = (re.search(r'(?<![\d/-])(\d+/\d+|\d+)\s?(?:"|IN\b)', text)
            or re.search(r"(?<![\d/-])(\d/\d)(?![\d/])", text)
            or re.search(r"\b(?:BV|PIPE PVC|GV)\s(\d+)\b|^(\d+)\s(?:RW|PVC)\b", text))
    if size:
        out["size"] = next(g for g in size.groups() if g) + " in"
    return out


def category(descriptions: list[str]) -> str | None:
    hits = {name for d in descriptions for name, (pattern, _) in TAXONOMY.items() if re.search(pattern, d.upper())}
    return hits.pop() if len(hits) == 1 else None
