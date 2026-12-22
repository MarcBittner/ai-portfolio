"""Turn an HL7 v2 ORU^R01 or a FHIR Bundle into one normalised lab report."""

import json
from dataclasses import dataclass, field


class Rejected(ValueError):
    """The message cannot be filed. `code` is set when mapping a local test code would fix it."""

    def __init__(self, reason: str, code: str | None = None):
        super().__init__(reason)
        self.code = code
        self.report: Report | None = None


@dataclass
class Report:
    message_id: str
    source: str
    mrn: str
    birth_date: str
    collected: str
    results: list[tuple[str, float]] = field(default_factory=list)


def _date(raw: str) -> str:
    digits = raw.replace("-", "")[:8]
    if len(digits) != 8 or not digits.isdigit():
        raise Rejected(f"unreadable date '{raw}'")
    return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"


def _number(raw: object) -> float:
    try:
        value = float(str(raw).lstrip("<>"))
    except ValueError:
        raise Rejected(f"unreadable result value '{raw}'") from None
    if not 0 <= value < 100000:
        raise Rejected(f"result value out of range: {raw}")
    return value


def parse_hl7(text: str) -> Report:
    segments = [line.split("|") for line in text.strip().replace("\r", "\n").split("\n") if line]

    def get(seg: list[str], index: int) -> str:
        return seg[index] if index < len(seg) else ""

    by_name = {seg[0]: seg for seg in segments}
    if not {"MSH", "PID", "OBR"} <= by_name.keys():
        raise Rejected("HL7 message lacks an MSH, PID or OBR segment")
    msh, pid, obr = by_name["MSH"], by_name["PID"], by_name["OBR"]
    report = Report(
        # MSH-1 is the separator itself, so MSH-10 sits at list index 9.
        message_id=get(msh, 9),
        source="HL7 v2",
        mrn=get(pid, 3).split("^")[0],
        birth_date=_date(get(pid, 7)),
        collected=_date(get(obr, 7)),
    )
    for seg in segments:
        if seg[0] == "OBX":
            report.results.append((get(seg, 3).split("^")[0], _number(get(seg, 5))))
    return report


def parse_fhir(text: str) -> Report:
    try:
        bundle = json.loads(text)
        resources = [entry["resource"] for entry in bundle["entry"]]
        patient = next(r for r in resources if r["resourceType"] == "Patient")
        observations = [r for r in resources if r["resourceType"] == "Observation"]
        report = Report(
            message_id=bundle["identifier"]["value"],
            source="FHIR R4",
            mrn=patient["identifier"][0]["value"],
            birth_date=_date(patient["birthDate"]),
            collected=_date(observations[0]["effectiveDateTime"]),
        )
        for obs in observations:
            report.results.append((obs["code"]["coding"][0]["code"], _number(obs["valueQuantity"]["value"])))
    except (KeyError, IndexError, TypeError, StopIteration, json.JSONDecodeError) as error:
        raise Rejected(f"not a usable FHIR bundle ({type(error).__name__})") from None
    return report


def parse(text: str) -> Report:
    report = parse_fhir(text) if text.lstrip().startswith("{") else parse_hl7(text)
    if not report.message_id or not report.mrn or not report.results:
        raise Rejected("message id, record number or results are missing")
    return report
