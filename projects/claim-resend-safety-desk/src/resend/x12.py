"""Reads and writes the X12 files this desk needs: 837 claims out, 999 and 277CA answers in."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation

MAX_SEGMENTS = 20_000


class FileError(ValueError):
    pass


@dataclass
class Submission:
    """One claim in one 837 file."""

    claim: str
    control: str  # ISA13, names the interchange
    group: str  # GS06, named by a 999
    reference: str  # BHT03, named by a 277CA
    set_control: str
    at: datetime
    frequency: str
    original: str
    facts: dict[str, str]


@dataclass
class Outcome:
    """What a 277CA says about one claim."""

    claim: str
    reference: str
    category: str
    code: str
    entity: str
    message: str
    payer_number: str
    at: datetime


@dataclass
class Receipt:
    """A 999, or a TA1 for the whole interchange."""

    group: str
    control: str
    accepted: bool
    refused_sets: list[str]
    note: str
    at: datetime


@dataclass
class Lookup:
    """The clearinghouse was asked for an interchange and did not have it."""

    control: str
    at: datetime


@dataclass
class Read:
    submissions: list[Submission] = field(default_factory=list)
    outcomes: list[Outcome] = field(default_factory=list)
    receipts: list[Receipt] = field(default_factory=list)
    lookups: list[Lookup] = field(default_factory=list)


def segments(text: str) -> tuple[list[list[str]], str]:
    """Separators come from the ISA line itself, as the standard has it."""
    text = text.lstrip("\ufeff \r\n\t")
    if not text.startswith("ISA") or len(text) < 106:
        raise FileError("An X12 file starts with ISA and has at least 106 characters.")
    element, component, end = text[3], text[104], text[105]
    if element.isalnum() or end.isalnum() or text[:106].count(element) != 16:
        raise FileError("The ISA line does not have its 16 fields in their fixed places. Paste the file as it was sent.")
    rows = [s.strip("\r\n ").split(element) for s in text.split(end) if s.strip()]
    if len(rows) > MAX_SEGMENTS:
        raise FileError("The file is too long for this desk.")
    if rows[-1][0] != "IEA":
        raise FileError("The file is cut off: its last segment is not IEA.")
    if at(rows[-1], 2) != at(rows[0], 13):
        raise FileError("The control numbers in ISA and IEA differ, so the file is not whole.")
    return rows, component


def at(row: list[str], i: int) -> str:
    return row[i].strip() if i < len(row) else ""


def moment(day: str, clock: str) -> datetime:
    try:
        return datetime.strptime(("20" + day if len(day) == 6 else day) + (clock + "0000")[:4], "%Y%m%d%H%M")
    except ValueError as e:
        raise FileError(f'"{day} {clock}" is not a date and time.') from e


def _day(raw: str) -> str:
    try:
        return datetime.strptime(raw[:8], "%Y%m%d").date().isoformat()
    except ValueError:
        return ""


def money(raw: str) -> str:
    try:
        x = Decimal(raw)
        return f"{x:.2f}" if x.is_finite() and abs(x) < 10**9 else ""
    except InvalidOperation:
        return ""


def read(text: str) -> Read:
    m = re.fullmatch(r"\s*LOOKUP (\w{1,9}) NOT FOUND (\d{4}-\d\d-\d\d[T ]\d\d:\d\d)\s*", text)
    if m:
        try:
            return Read(lookups=[Lookup(m[1], datetime.fromisoformat(m[2]))])
        except ValueError as e:
            raise FileError(f'"{m[2]}" is not a date and time.') from e
    rows, sub = segments(text)
    isa = rows[0]
    control, when = at(isa, 13), moment(at(isa, 9), at(isa, 10))
    out = Read()
    out.receipts += [Receipt("", at(r, 1), at(r, 4) != "R", [], f"TA1 {at(r, 5)}", when) for r in rows if r[0] == "TA1"]
    group = ""
    body: list[list[str]] = []
    for r in rows:
        if r[0] == "GS":
            group = at(r, 6)
        elif r[0] == "ST":
            body = [r]
        elif r[0] == "SE":
            kind = at(body[0], 1) if body else ""
            if kind == "837":
                out.submissions += _claims(body, sub, control, group, when)
            elif kind == "277":
                out.outcomes += _statuses(body, sub, when)
            elif kind == "999":
                out.receipts.append(_receipt(body, when))
            else:
                raise FileError(f"The file holds a {kind or 'transaction without a number'}. This desk reads 837, 999, 277CA and TA1.")
            body = []
        elif body:
            body.append(r)
    if not (out.submissions or out.outcomes or out.receipts):
        raise FileError("No claim and no answer was found in this file.")
    return out


def _claims(body: list[list[str]], sub: str, control: str, group: str, when: datetime) -> list[Submission]:
    reference, npi = "", ""
    member: dict[str, str] = {}
    patient: dict[str, str] = {}
    who = ""
    out: list[Submission] = []
    inside = False  # after CLM, SBR and NM1 name other insurers and providers of that one claim
    for r in body:
        tag = r[0]
        if tag == "HL":
            inside = False
        elif inside and tag in ("SBR", "NM1", "DMG"):
            continue
        if tag == "BHT":
            reference = at(r, 3)
        elif tag == "HL":
            if at(r, 3) in ("20", "22"):
                member, patient = {}, {}
        elif tag == "SBR":
            member["relation"] = "self" if at(r, 2) == "18" else "dependent"
        elif tag == "NM1":
            who = at(r, 1)
            name = f"{at(r, 3)}, {at(r, 4)}".strip(", ").upper()
            if who == "85":
                npi = at(r, 9)
            elif who == "IL":
                member |= {"member_name": name, "member_id": at(r, 9)}
            elif who == "QC":
                patient["patient"] = name
            elif who == "PR":
                member |= {"payer": at(r, 3), "payer_id": at(r, 9)}
        elif tag == "DMG":
            (member if who == "IL" else patient)["dob" if who != "IL" else "member_dob"] = _day(at(r, 2))
        elif tag == "CLM":
            inside = True
            place = at(r, 5).split(sub)
            facts = {"npi": npi, **member, "patient": patient.get("patient", member.get("member_name", "")), "dob": patient.get("dob", member.get("member_dob", "")),
                     "charge": money(at(r, 2)), "dx": "", "cpt": "", "service_date": ""}
            out.append(Submission(at(r, 1), control, group, reference, at(body[0], 2), when, at(place, 2) or "1", "", facts))
        elif out and tag == "REF" and at(r, 1) == "F8":
            out[-1].original = at(r, 2)
        elif out and tag == "HI" and not out[-1].facts["dx"]:
            out[-1].facts["dx"] = at(at(r, 1).split(sub), 1)
        elif out and tag in ("SV1", "SV2", "SV3") and not out[-1].facts["cpt"]:
            out[-1].facts["cpt"] = at(at(r, 2 if tag == "SV2" else 1).split(sub), 1)
        elif out and tag == "DTP" and at(r, 1) in ("472", "434") and not out[-1].facts["service_date"]:
            out[-1].facts["service_date"] = _day(at(r, 3))
    return out


def _statuses(body: list[list[str]], sub: str, when: datetime) -> list[Outcome]:
    reference, level = "", ""
    out: list[Outcome] = []
    for r in body:
        if r[0] == "HL":
            level = at(r, 3)
        elif r[0] == "TRN" and level == "21":
            reference = at(r, 2)
        elif r[0] == "TRN" and level == "PT":
            out.append(Outcome(at(r, 2), reference, "", "", "", "", "", when))
        elif r[0] == "STC" and level == "PT" and out and not out[-1].category:
            parts = at(r, 1).split(sub)
            out[-1].category, out[-1].code, out[-1].entity, out[-1].message = at(parts, 0), at(parts, 1), at(parts, 2), at(r, 12)
        elif r[0] == "REF" and at(r, 1) == "1K" and level == "PT" and out:
            out[-1].payer_number = at(r, 2)
    return out


def _receipt(body: list[list[str]], when: datetime) -> Receipt:
    group, refused, current, verdict, notes = "", [], "", "A", []
    for r in body:
        if r[0] == "AK1":
            group = at(r, 2)
        elif r[0] == "AK2":
            current = at(r, 2)
        elif r[0] in ("IK3", "IK4"):
            notes.append(" ".join(x for x in r if x))
        elif r[0] == "IK5" and at(r, 1) in ("R", "M", "W", "X"):
            refused.append(current)
        elif r[0] == "AK9":
            verdict = at(r, 1)
    return Receipt(group, "", verdict not in ("R", "M", "W", "X"), refused, "; ".join(notes[:3]), when)


def clean(x: str) -> str:
    """X12 separators inside a name would shift the fields after it."""
    return re.sub(r"[*:~^\r\n]", " ", x).strip()


def envelope(kind: str, code: str, version: str, control: int, when: datetime, sender: str, receiver: str, body: list[str]) -> str:
    nine = f"{control:09d}"
    isa = f"ISA*00*{'':10}*00*{'':10}*ZZ*{sender:<15}*ZZ*{receiver:<15}*{when:%y%m%d}*{when:%H%M}*^*00501*{nine}*0*T*:"
    st = f"ST*{kind}*0001*{version}"
    rows = [isa, f"GS*{code}*{sender}*{receiver}*{when:%Y%m%d}*{when:%H%M}*{control}*X*{version}", st, *body, f"SE*{len(body) + 2}*0001", f"GE*1*{control}", f"IEA*1*{nine}"]
    return "~\n".join(rows) + "~\n"


def _nm(code: str, name: str) -> str:
    last, _, first = clean(name).partition(", ")
    return f"NM1*{code}*1*{last}*{first}"


def build_837(claims: list[tuple[dict[str, str], str, str]], control: int, when: datetime) -> str:
    """`claims` holds the record, the frequency code and the payer's claim number for a correction."""
    body = [f"BHT*0019*00*B{control:09d}*{when:%Y%m%d}*{when:%H%M}*CH", "NM1*41*2*HILLVIEW CLINIC*****46*HILLVIEW", "PER*IC*BILLING OFFICE*TE*5555550100",
            "NM1*40*2*SAMPLE CLEARINGHOUSE*****46*SAMPLECH"]
    hl = 0
    for npi in dict.fromkeys(c["npi"] for c, _, _ in claims):
        hl += 1
        provider = hl
        body += [f"HL*{hl}**20*1", f"NM1*85*2*HILLVIEW CLINIC*****XX*{npi}", "N3*1 SAMPLE ROAD", "N4*SPRINGFIELD*IL*627010000", "REF*EI*000000000"]
        for c, frequency, original in (x for x in claims if x[0]["npi"] == npi):
            own = c["relation"] == "self"
            hl += 1
            body += [f"HL*{hl}*{provider}*22*{0 if own else 1}", f"SBR*P*{'18' if own else ''}*******CI", f"{_nm('IL', c['member_name'])}****MI*{clean(c['member_id'])}",
                     "N3*2 SAMPLE ROAD", "N4*SPRINGFIELD*IL*627010000", f"DMG*D8*{c['member_dob'].replace('-', '')}*U",
                     f"NM1*PR*2*{clean(c['payer'])}*****PI*{c['payer_id']}"]
            if not own:
                hl += 1
                body += [f"HL*{hl}*{hl - 1}*23*0", "PAT*19", _nm("QC", c["patient"]), "N3*2 SAMPLE ROAD", "N4*SPRINGFIELD*IL*627010000", f"DMG*D8*{c['dob'].replace('-', '')}*U"]
            body += [f"CLM*{c['id']}*{c['charge']}***11:B:{frequency}*Y*A*Y*Y"]
            body += [f"REF*F8*{original}"] if original else []
            body += [f"HI*ABK:{c['dx']}", "LX*1", f"SV1*HC:{c['cpt']}*{c['charge']}*UN*1***1", f"DTP*472*D8*{c['service_date'].replace('-', '')}"]
    return envelope("837", "HC", "005010X222A1", control, when, "HILLVIEW", "SAMPLECH", body)


def build_999(group: str, control: int, when: datetime) -> str:
    return envelope("999", "FA", "005010X231A1", control, when, "SAMPLECH", "HILLVIEW", [f"AK1*HC*{group}*005010X222A1", "AK2*837*0001*005010X222A1", "IK5*A", "AK9*A*1*1*1"])


def build_277(reference: str, rows: list[tuple[Submission, str, str, str]], control: int, when: datetime) -> str:
    """`rows` holds a claim, its status as 'A7:164:IL', the payer's number for it and a free text message."""
    body = [f"BHT*0085*08*R{control:09d}*{when:%Y%m%d}*{when:%H%M}*TH", "HL*1**20*1", "NM1*AY*2*SAMPLE CLEARINGHOUSE*****46*SAMPLECH", f"TRN*1*R{control:09d}",
            f"DTP*050*D8*{when:%Y%m%d}", f"DTP*009*D8*{when:%Y%m%d}", "HL*2*1*21*1", "NM1*41*2*HILLVIEW CLINIC*****46*HILLVIEW", f"TRN*2*{reference}",
            f"STC*A1:19:PR*{when:%Y%m%d}*WQ*{sum((Decimal(s.facts['charge']) for s, *_ in rows), Decimal(0))}", "HL*3*2*19*1", "NM1*85*2*HILLVIEW CLINIC*****XX*" + (rows[0][0].facts["npi"] if rows else "")]
    for i, (s, status, number, message) in enumerate(rows, 4):
        body += [f"HL*{i}*3*PT", f"{_nm('QC', s.facts['patient'])}****MI*{s.facts['member_id']}", f"TRN*2*{s.claim}", f"STC*{status}*{when:%Y%m%d}*{'WQ' if status[:2] in ('A1', 'A2') else 'U'}*{s.facts['charge']}{'*' * 8 + clean(message) if message else ''}"]
        body += [f"REF*1K*{number}"] if number else []
        body += [f"DTP*472*D8*{s.facts['service_date'].replace('-', '')}"]
    return envelope("277", "HN", "005010X214", control, when, "SAMPLECH", "HILLVIEW", body)
