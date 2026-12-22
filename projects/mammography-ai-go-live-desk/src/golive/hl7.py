"""Minimal HL7 v2 reader for the order message that has to match the images."""


def parse(message: str) -> dict[str, list[list[str]]]:
    segments: dict[str, list[list[str]]] = {}
    for line in message.replace("\r", "\n").split("\n"):
        if line.strip():
            fields = line.strip().split("|")
            segments.setdefault(fields[0], []).append(fields)
    return segments


def field(msg: dict, segment: str, index: int, component: int = 0) -> str:
    rows = msg.get(segment)
    if not rows or index >= len(rows[0]):
        return ""
    parts = rows[0][index].split("^")
    return parts[component] if component < len(parts) else ""


def order_keys(message: str) -> tuple[str, str]:
    """(patient id from PID-3, accession from OBR-18)."""
    msg = parse(message)
    return field(msg, "PID", 3), field(msg, "OBR", 18)


def order(accession: str, patient_id: str, stamp: str) -> str:
    obr = ["OBR", "1", f"ORD{accession[-4:]}", "", "MAMSCR^Screening mammogram"] + [""] * 13 + [accession]
    return "\n".join([
        f"MSH|^~\\&|RIS|SITE|AIGATEWAY|SITE|{stamp}||ORM^O01|{accession}|P|2.5.1",
        f"PID|1||{patient_id}^^^SITE||TEST^PATIENT",
        "ORC|NW",
        "|".join(obr),
    ])
