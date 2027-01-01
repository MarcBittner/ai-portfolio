"""The made-up practice: 96 adults with high blood pressure on record, none of them pregnant.

Five can be chosen on the page. The others only count in the quality number.
"""

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import fhir
from .pairs import LOCAL, utc
from .records import Record

TODAY = date(2026, 12, 21)  # the page's made-up Monday
NURSE = {"resourceType": "Practitioner", "id": "nurse-ines-ferro", "name": [{"text": "Ines Ferro"}]}
SEED = 11
OTHERS = 91


@dataclass
class Chart:
    patient: dict
    resources: list[dict] = field(default_factory=list)


def _at(day: str, clock: str) -> str:
    return datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=LOCAL).isoformat()


def _z(day: str, clock: str) -> str:
    return utc(datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=LOCAL))


class _Builder:
    def __init__(self, ident: str, name: str, born: str):
        self.id = ident
        patient = {"resourceType": "Patient", "id": ident, "name": [{"text": name}], "birthDate": born}
        condition = {
            "resourceType": "Condition",
            "id": f"{ident}-htn",
            "clinicalStatus": {
                "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]
            },
            "code": {"text": "High blood pressure"},
            "subject": {"reference": f"Patient/{ident}"},
        }
        self.chart = Chart(patient, [condition])
        self.n = 0
        for kind, name_ in (("cuff", "Home blood pressure cuff"), ("band", "Wristband")):
            self.add({"resourceType": "Device", "id": f"{ident}-{kind}", "deviceName": [
                {"name": name_, "type": "user-friendly-name"}]})  # fmt: skip

    def add(self, resource: dict) -> None:
        self.chart.resources.append(resource)

    def number(self, source: str) -> str:
        self.n += 1
        return f"{self.id}-{source}-{self.n}"

    def bp(self, source: str, taken: str, systolic: float, diastolic: float, **kw) -> str:
        emergency = kw.pop("emergency", False)
        number = kw.pop("number", None) or self.number(source)
        record = Record(source, number, taken, systolic, diastolic, **kw)
        encounter = device = None
        if source == "practice":
            encounter = f"{number}-visit"
            if not any(r["id"] == encounter for r in self.chart.resources):
                system = "http://terminology.hl7.org/CodeSystem/v3-ActCode"
                self.add({"resourceType": "Encounter", "id": encounter, "status": "finished",
                          "class": {"system": system, "code": "EMER" if emergency else "AMB"},
                          "subject": {"reference": f"Patient/{self.id}"}})  # fmt: skip
        if source == "home":
            device = f"{self.id}-cuff"
        self.add(fhir.blood_pressure(self.id, record, encounter, device))
        if source == "outside":
            version = f"Observation/{number}/_history/{record.version}"
            self.add({"resourceType": "Provenance", "id": f"{number}-received-{record.version}",
                      "target": [{"reference": version}], "recorded": f"{taken[:10]}T17:00:00-05:00",
                      "agent": [{"who": {"display": "Outside specialist"}}]})  # fmt: skip
        return number

    def value(self, source: str, taken: str, code: str, name: str, value: float, unit: str) -> None:
        o = fhir.observation(self.number(source), self.id, source, taken, code, name)
        o["valueQuantity"] = fhir.quantity(value, unit)
        if source == "wristband":
            o["device"] = {"reference": f"Device/{self.id}-band"}
        self.add(o)

    def pulse(self, day: str, rate: int) -> None:
        self.value("wristband", _at(day, "07:05"), "40443-4", "Resting pulse", rate, "/min")

    def lab(self, day: str, code: str, name: str, value: float, unit: str) -> None:
        self.value("lab", _at(day, "08:30"), code, name, value, unit)


def _marisol() -> Chart:
    p = _Builder("marisol-vance", "Marisol Vance", "1980-03-09")
    p.bp("practice", _at("2026-12-18", "09:40"), 128, 82)
    p.bp("outside", _z("2026-12-18", "09:40"), 182, 82)
    p.pulse("2026-12-18", 71)
    p.bp("home", _at("2026-12-17", "07:10"), 134, 86)
    p.bp("home", _at("2026-12-16", "07:15"), 131, 84)
    p.lab("2026-12-11", "4548-4", "HbA1c (three-month blood sugar)", 5.6, "%")
    p.lab("2026-12-11", "13457-7", "LDL cholesterol", 118, "mg/dL")
    p.lab("2026-12-11", "2160-0", "Creatinine (kidney test)", 0.8, "mg/dL")
    p.pulse("2026-12-02", 68)
    p.bp("outside", _z("2026-11-12", "14:05"), 136, 88)
    p.bp("practice", _at("2026-10-06", "11:20"), 138, 86)
    p.bp("outside", _z("2026-10-06", "11:20"), 138, 86)
    p.lab("2026-10-06", "2823-3", "Potassium", 4.2, "mmol/L")
    return p.chart


def _rosa() -> Chart:
    p = _Builder("rosa-ilves", "Rosa Ilves", "1968-07-21")
    p.bp("home", _at("2026-12-15", "20:30"), 132, 84)
    p.bp("outside", _z("2026-12-15", "20:30"), 132, 84)
    # The correction arrives before the first version.
    number = p.number("practice")
    p.bp("practice", _at("2026-11-20", "10:15"), 134, 84, number=number, version=2, status="corrected")
    p.bp("practice", _at("2026-11-20", "10:15"), 150, 84, number=number)
    p.bp("outside", _z("2026-10-14", "09:00"), 142, 88)
    p.bp("outside", _z("2026-10-14", "09:00"), 142, 88)
    p.pulse("2026-12-10", 74)
    p.lab("2026-11-20", "2160-0", "Creatinine (kidney test)", 0.9, "mg/dL")
    return p.chart


def _keisha() -> Chart:
    p = _Builder("keisha-bramwell", "Keisha Bramwell", "1987-01-30")
    p.bp("practice", _at("2026-12-14", "14:00"), 148, 92)
    p.bp("practice", _at("2026-12-14", "14:05"), 138, 88)
    p.bp("practice", _at("2026-12-05", "23:10"), 176, 104, emergency=True)
    number = p.number("practice")
    p.bp("practice", _at("2026-11-03", "09:30"), 118, 74, number=number)
    p.bp("practice", _at("2026-11-03", "09:30"), 118, 74, number=number, version=2, status="entered-in-error")
    p.pulse("2026-12-14", 79)
    p.lab("2026-12-14", "13457-7", "LDL cholesterol", 101, "mg/dL")
    return p.chart


def _hana() -> Chart:
    p = _Builder("hana-okabe", "Hana Okabe", "1975-11-02")
    p.bp("practice", _at("2026-12-09", "13:30"), 132, 86)
    p.bp("outside", _z("2026-12-09", "13:30"), 17.6, 11.5, unit="kPa")
    p.bp("home", _at("2026-12-07", "06:50"), 128, 80)
    p.bp("home", _at("2026-12-03", "06:55"), 128, 80)
    p.pulse("2026-12-09", 66)
    p.lab("2026-12-09", "2823-3", "Potassium", 3.9, "mmol/L")
    return p.chart


def _noor() -> Chart:
    p = _Builder("noor-haddad", "Noor Haddad", "1963-05-17")
    p.bp("practice", _at("2026-12-04", "15:45"), 134, 82)
    p.bp("practice", _at("2026-10-22", "10:00"), 136, 84)
    p.bp("outside", _z("2026-10-22", "10:00"), 146, 84)
    p.bp("home", _at("2026-11-18", "08:00"), 138, 84)
    p.pulse("2026-12-04", 70)
    p.lab("2026-10-22", "4548-4", "HbA1c (three-month blood sugar)", 5.9, "%")
    return p.chart


def _other(r: random.Random, n: int) -> Chart:
    born = date(1945, 1, 1) + timedelta(days=r.randrange(0, 20000))
    born = max(born, date(1945, 1, 1))
    p = _Builder(f"patient-{n}", f"Made-up patient {n}", born.isoformat())
    if r.random() < 0.03:
        return p.chart  # no reading this year
    days = sorted(r.sample(range(5, 345), r.randrange(2, 7)))
    latest_controlled = r.random() < 0.67
    for i, offset in enumerate(days):
        day = (date(2026, 1, 1) + timedelta(days=offset)).isoformat()
        last = i == len(days) - 1
        low = latest_controlled if last else r.random() < 0.5
        systolic = r.randrange(112, 139, 2) if low else r.randrange(142, 168, 2)
        diastolic = r.randrange(68, 89, 2) if low else r.randrange(82, 101, 2)
        clock = f"{r.randrange(8, 17):02d}:{r.randrange(0, 60):02d}"
        if r.random() < 0.35:
            p.bp("home", _at(day, clock), systolic, diastolic)
            continue
        p.bp("practice", _at(day, clock), systolic, diastolic)
        if r.random() < 0.5:  # the specialist's record repeats it
            # Only older readings are ever wrong here, so the one open question is on a chosen patient.
            wrong = 20 if not last and r.random() < 0.09 else 0
            p.bp("outside", _z(day, clock), systolic + wrong, diastolic)
    return p.chart


def practice() -> dict[str, Chart]:
    r = random.Random(SEED)
    charts = [_marisol(), _rosa(), _keisha(), _hana(), _noor()] + [_other(r, n) for n in range(1, OTHERS + 1)]
    for chart in charts:
        for resource in [chart.patient, *chart.resources]:
            fhir.check(resource)
    return {c.patient["id"]: c for c in charts}


CHOOSABLE = ["marisol-vance", "rosa-ilves", "keisha-bramwell", "hana-okabe", "noor-haddad"]
