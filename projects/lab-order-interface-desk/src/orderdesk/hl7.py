"""Just enough HL7 v2 for lab orders (ORM^O01) and results (ORU^R01)."""


def parse(message: str) -> dict[str, list[list[str]]]:
    segments: dict[str, list[list[str]]] = {}
    for line in message.replace("\n", "\r").split("\r"):
        if not line:
            continue
        fields = line.split("|")
        # MSH-1 is the field separator itself, so MSH fields are shifted by one.
        if fields[0] == "MSH":
            fields.insert(1, "|")
        segments.setdefault(fields[0], []).append(fields)
    return segments


def field(msg: dict, segment: str, number: int, component: int = 1) -> str:
    rows = msg.get(segment)
    if not rows or number >= len(rows[0]):
        return ""
    parts = rows[0][number].split("^")
    return parts[component - 1] if component <= len(parts) else ""


def build(*segments: list) -> str:
    return "\r".join("|".join(str(f) for f in s) for s in segments)


def order(control: str, site: str, mrn: str, placer: str, code: str, npi: str, specimen: str) -> str:
    provider = f"{npi}^Okafor^Dana" if npi else ""
    return build(
        ["MSH", "^~\\&", "EPIC", site, "LABSYS", "LAB", "202601120800", "", "ORM^O01", control, "P", "2.5.1"],
        ["PID", "1", "", f"{mrn}^^^{site}^MR", "", "Sample^Patient"],
        ["ORC", "NW", placer, "", "", "", "", "", "", "", "", "", provider],
        ["OBR", "1", placer, "", f"{code}^MRD test^L", "", "", "", "", "", "", "", "", "", "", specimen],
    )


def result(control: str, site: str, mrn: str, placer: str, filler: str) -> str:
    return build(
        ["MSH", "^~\\&", "LABSYS", "LAB", "EPIC", site, "202601120900", "", "ORU^R01", control, "P", "2.5.1"],
        ["PID", "1", "", f"{mrn}^^^{site}^MR", "", "Sample^Patient"],
        ["ORC", "RE", placer, filler],
        ["OBR", "1", placer, filler, "MRD-BM^MRD test, bone marrow^L"],
        ["OBX", "1", "ST", "MRD^Residual disease^L", "1", "Not detected", "", "", "", "", "", "F"],
    )
