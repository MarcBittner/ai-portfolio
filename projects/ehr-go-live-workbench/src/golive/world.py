"""Three invented medical practices, their EHR quirks, patients, calendars and the HL7 feed each one sends.

Everything is generated from fixed seeds so every visitor sees the same data. No real person, practice, payer or number is used.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from . import hl7

DEMO_TODAY = date(2026, 12, 21)
GRID_MIN = 20
HOLIDAYS = {date(2026, 12, 25), date(2027, 1, 1)}

FAMILY = ["Alvarez", "Bennett", "Cho", "Dalton", "Eriksen", "Farouk", "Greene", "Hollis", "Ibarra", "Jansen", "Kowalski", "Lindqvist", "Moreau",
          "Nakamura", "Okafor", "Petrov", "Quinn", "Rinaldi", "Sato", "Tran", "Underhill", "Varga", "Whitlock", "Yilmaz", "Zielinski"]
GIVEN = ["Ana", "Ben", "Chloe", "Dev", "Elena", "Felix", "Grace", "Hugo", "Iris", "Jonas", "Kira", "Leo", "Maya", "Noah", "Olive", "Priya", "Quentin",
         "Rosa", "Sam", "Tessa", "Umar", "Vera", "Wes", "Xena", "Yusuf"]
PAYERS = [("Northwind Health PPO", "NWH", "NWH-PPO"), ("Meridian Care HMO", "MRD", "MRD-HMO"), ("Summit Medicare Advantage", "SUM", "SUM-MA")]


@dataclass
class ApptType:
    id: str
    name: str
    minutes: int
    cpt: str = ""
    prior_auth: bool = False
    new_patient: bool = False
    note: str = ""


@dataclass
class Provider:
    id: str
    family: str
    given: str
    types: list[str]
    days: tuple[int, ...] = (0, 1, 2, 3, 4)
    start: tuple[int, int] = (8, 0)
    end: tuple[int, int] = (16, 0)

    @property
    def name(self) -> str:
        return f"Dr. {self.given} {self.family}"


@dataclass
class Patient:
    mrn: str
    eid: str
    family: str
    given: str
    dob: str
    sex: str
    phone: str
    payer: str
    plan: str
    member_id: str
    active: bool = True
    role: str = ""

    @property
    def name(self) -> str:
        return f"{self.given} {self.family}"


@dataclass
class Practice:
    id: str
    prefix: str
    name: str
    specialty: str
    city: str
    tz: str
    ehr: str
    ehr_note: str
    phone_stack: str
    calls_per_day: int
    agents: list[str]
    mrn_authority: str
    insurance_source: str
    ts_style: str
    types: list[ApptType]
    ehr_codes: dict[str, str]
    providers: list[Provider]
    escalation_truth: str
    red_flags: list[str]
    restricted: dict[str, str]
    routine_refill: str
    initial: dict
    patients: list[Patient] = field(default_factory=list)
    feed: list[dict] = field(default_factory=list)
    appts: list[dict] = field(default_factory=list)

    def type(self, tid: str) -> ApptType:
        return next(t for t in self.types if t.id == tid)


def _practices() -> list[Practice]:
    lks = Practice(
        id="lakeshore", prefix="LKS", name="Lakeshore Digestive Health", specialty="Gastroenterology", city="Chicago, IL", tz="America/Chicago",
        ehr="Epic-style EHR", ehr_note="HL7 v2 SIU/ADT out of the scheduling module, FHIR R4 Appointment write-back",
        phone_stack="Twilio Elastic SIP trunk to the clinic's existing PBX", calls_per_day=310,
        agents=["Scheduling & Refills", "Pre-Visit Intake"], mrn_authority="LKS-MRN", insurance_source="IN1", ts_style="local",
        types=[ApptType("NPV40", "New patient consult", 40, "99204", False, True), ApptType("FUP20", "Follow-up visit", 20, "99213"),
               ApptType("COL60", "Colonoscopy", 60, "45378", True, False, "Bowel prep instructions go out 7 days before."),
               ApptType("EGD45", "Upper endoscopy", 45, "43235", True)],
        ehr_codes={"GI-NEW": "NPV40", "GI-FU": "FUP20", "GI-COL": "COL60", "GI-EGD": "EGD45"},
        providers=[Provider("P101", "Okonkwo", "Amara", ["NPV40", "FUP20", "COL60", "EGD45"]), Provider("P102", "Lindgren", "Peter", ["NPV40", "FUP20", "COL60"], (0, 1, 3, 4))],
        escalation_truth="+1 312 555 0142 (RN triage line, staffed 24 h)",
        red_flags=["blood", "severe pain", "black stool", "fever", "vomiting"], restricted={"hydrocodone": "controlled substance", "oxycodone": "controlled substance"},
        routine_refill="omeprazole 20 mg",
        initial={"interface_tz": "UTC", "mrn_authority": "LKS-MRN", "insurance_source": "IN1", "prior_auth_types": ["EGD45"],
                 "escalation_clinical": "+1 312 555 0142 (RN triage line, staffed 24 h)"},
    )
    mpl = Practice(
        id="maple", prefix="MPL", name="Maple Street Internal Medicine", specialty="Internal medicine", city="Brooklyn, NY", tz="America/New_York",
        ehr="eClinicalWorks-style EHR", ehr_note="HL7 v2 only, patients carry two identifiers, FHIR write-back through a certified third-party API",
        phone_stack="Twilio Programmable Voice, calls forwarded from the front desk", calls_per_day=240,
        agents=["Patient Registration", "Scheduling & Refills", "Patient Education"], mrn_authority="MAPLE-MRN", insurance_source="IN1", ts_style="offset",
        types=[ApptType("NPV60", "New patient physical", 60, "99386", False, True), ApptType("FUP20", "Follow-up visit", 20, "99213"),
               ApptType("ANN40", "Annual wellness visit", 40, "99396"), ApptType("TCM30", "Post-discharge visit", 30, "99496")],
        ehr_codes={"IM-NEW60": "NPV60", "IM-FU20": "FUP20", "IM-ANN": "ANN40", "IM-TCM": "TCM30"},
        providers=[Provider("P201", "Haddad", "Layla", ["NPV60", "FUP20", "ANN40", "TCM30"]), Provider("P202", "Brennan", "Colm", ["FUP20", "ANN40", "TCM30"], (1, 2, 3, 4))],
        escalation_truth="+1 718 555 0177 (on-call nurse, 7 am to 9 pm)",
        red_flags=["chest pain", "short of breath", "fainted", "confused", "fever"], restricted={"alprazolam": "controlled substance", "oxycodone": "controlled substance"},
        routine_refill="lisinopril 10 mg",
        initial={"interface_tz": "America/New_York", "mrn_authority": "MAPLE-EID", "insurance_source": "IN1", "prior_auth_types": [],
                 "escalation_clinical": "+1 718 555 0177 (on-call nurse, 7 am to 9 pm)"},
    )
    hss = Practice(
        id="harbor", prefix="HSS", name="Harbor Skin & Surgery", specialty="Dermatology", city="San Diego, CA", tz="America/Los_Angeles",
        ehr="Cerner-style EHR", ehr_note="HL7 v2 SIU with a custom Z-segment for insurance, FHIR R4 for slots and appointments",
        phone_stack="Legacy PBX with a SIP gateway, two clinic locations", calls_per_day=420,
        agents=["Scheduling & Refills", "Pre-Visit Intake", "Patient Registration"], mrn_authority="HSS-MRN", insurance_source="IN1", ts_style="offset",
        types=[ApptType("NPV30", "New patient skin check", 30, "99203", False, True), ApptType("FUP15", "Follow-up visit", 15, "99212"),
               ApptType("MOH60", "Mohs surgery", 60, "17311", True), ApptType("PST15", "Post-surgery wound check", 15, "99024")],
        ehr_codes={"DR-NEW": "NPV30", "DR-FU": "FUP15", "DR-MOHS": "MOH60", "DR-POST": "PST15"},
        providers=[Provider("P301", "Santos", "Marisol", ["NPV30", "FUP15", "MOH60", "PST15"]), Provider("P302", "Whitaker", "Ian", ["NPV30", "FUP15", "PST15"], (0, 2, 3, 4))],
        escalation_truth="+1 619 555 0119 (surgical nurse line, 24 h)",
        red_flags=["bleeding", "spreading redness", "fever", "pus"], restricted={"isotretinoin": "restricted program (iPLEDGE)", "oxycodone": "controlled substance"},
        routine_refill="tretinoin 0.025% cream",
        initial={"interface_tz": "America/Los_Angeles", "mrn_authority": "HSS-MRN", "insurance_source": "IN1", "prior_auth_types": ["MOH60"], "escalation_clinical": ""},
    )
    out = [lks, mpl, hss]
    for p in out:
        p.initial["type_map"] = {c: t for c, t in p.ehr_codes.items()}
    mpl.initial["type_map"].pop("IM-NEW60")
    return out


def _grid_cells(prov: Provider) -> int:
    return ((prov.end[0] * 60 + prov.end[1]) - (prov.start[0] * 60 + prov.start[1])) // GRID_MIN


def provider_slots(p: Practice, prov: Provider, atype: ApptType, day: date, busy: set[tuple[str, date, int]]) -> list[datetime]:
    """Free start times for one provider and appointment type on one day, as aware local datetimes."""
    if day in HOLIDAYS or day.weekday() not in prov.days or atype.id not in prov.types:
        return []
    tz = ZoneInfo(p.tz)
    need = -(-atype.minutes // GRID_MIN)
    base = datetime(day.year, day.month, day.day, prov.start[0], prov.start[1], tzinfo=tz)
    slots = []
    for c in range(_grid_cells(prov) - need + 1):
        if all((prov.id, day, c + k) not in busy for k in range(need)):
            slots.append(base + timedelta(minutes=c * GRID_MIN))
    return slots


def busy_cells(p: Practice, prov_id: str, start_local: datetime, minutes: int) -> list[tuple[str, date, int]]:
    prov = next(x for x in p.providers if x.id == prov_id)
    first = (start_local.hour * 60 + start_local.minute - (prov.start[0] * 60 + prov.start[1])) // GRID_MIN
    need = -(-minutes // GRID_MIN)
    return [(prov_id, start_local.date(), first + k) for k in range(need)]


def _fmt_ts(dt: datetime, style: str) -> str:
    base = dt.strftime("%Y%m%d%H%M")
    if style == "offset":
        off = dt.strftime("%z")
        return base + off
    return base


def _seg(name: str, fields: dict[int, str]) -> list[str]:
    n = max(fields)
    return [name, *[fields.get(i, "") for i in range(1, n + 1)]]


def _build_world(p: Practice, seed: int) -> None:
    rnd = random.Random(seed)
    tz = ZoneInfo(p.tz)
    roles = ["reschedule", "refill", "postop", "inactive", "new", "controlled"]
    p.patients = []
    for i in range(20):
        fam, giv = FAMILY[(i * 7 + seed) % len(FAMILY)], GIVEN[(i * 11 + seed * 3) % len(GIVEN)]
        payer, pc, plan = PAYERS[i % 3]
        p.patients.append(Patient(
            mrn=f"{p.prefix[0]}{100200 + i * 37 + seed}", eid=f"E{48000 + i * 211 + seed}", family=fam, given=giv,
            dob=f"{1948 + (i * 5) % 50}{1 + (i * 3) % 12:02d}{1 + (i * 7) % 27:02d}", sex="F" if i % 2 else "M",
            phone=f"({['312', '718', '619'][(seed - 1) % 3]}) 555-01{10 + i * 3:02d}", payer=payer, plan=plan, member_id=f"{pc}-{4400000 + i * 7919 + seed * 13}",
            active=(i != 3), role=roles[i] if i < len(roles) else ""))
    busy: set[tuple[str, date, int]] = set()
    appts: list[dict] = []
    days = [DEMO_TODAY + timedelta(days=d) for d in range(1, 15) if (DEMO_TODAY + timedelta(days=d)).weekday() < 5 and (DEMO_TODAY + timedelta(days=d)) not in HOLIDAYS]
    codes = list(p.ehr_codes)
    n = 0
    order = list(range(20)) + [rnd.randrange(20) for _ in range(6)]
    for pi in order:
        pat = p.patients[pi]
        for _ in range(60):
            code = codes[0] if rnd.random() < 0.3 else rnd.choice(codes)
            atype = p.type(p.ehr_codes[code])
            prov = rnd.choice([x for x in p.providers if atype.id in x.types])
            day = rnd.choice(days)
            slots = provider_slots(p, prov, atype, day, busy)
            if slots:
                start = rnd.choice(slots)
                break
        else:
            continue
        for cell in busy_cells(p, prov.id, start, atype.minutes):
            busy.add(cell)
        n += 1
        appts.append({"filler": f"F{p.prefix}{n:04d}", "mrn": pat.mrn, "provider": prov.id, "code": code, "type": atype.id, "start_local": start,
                      "start_utc": start.astimezone(ZoneInfo("UTC")), "minutes": atype.minutes, "status": "booked"})
    p.appts = appts

    def pid_seg(pat: Patient) -> list[str]:
        ids = f"{pat.mrn}^^^{p.mrn_authority}^MR"
        if p.id == "maple":
            ids = f"{pat.eid}^^^MAPLE-EID^EI~{pat.mrn}^^^MAPLE-MRN^MR"
        return _seg("PID", {1: "1", 3: ids, 5: f"{hl7.escape(pat.family)}^{hl7.escape(pat.given)}", 7: pat.dob, 8: pat.sex, 13: pat.phone})

    def ins_segs(pat: Patient) -> list[list[str]]:
        if p.id == "harbor":
            return [_seg("ZPD", {1: "1", 2: pat.payer, 3: pat.member_id})]
        return [_seg("IN1", {1: "1", 2: pat.plan, 3: pat.plan.split("-")[0], 4: pat.payer, 36: pat.member_id})]

    notes = ["Prefers calls after 3 PM \\T\\ no texts", "Needs interpreter (Spanish)", "Wife drops off \\T\\ waits, ok to speak with her", "Allergic to adhesive tape", ""]
    pat_by = {x.mrn: x for x in p.patients}
    prov_by = {x.id: x for x in p.providers}
    feed: list[dict] = []

    def msh(kind: str, event: str, ctrl: int) -> list[str]:
        return ["MSH", f"{p.prefix}-SCHED", p.name.upper().replace(" ", "_")[:20], "GOLIVE", "SIMBIE-IE", "202612210755", "", f"{kind}^{event}^{kind}_{event}", f"MC{ctrl:05d}", "P", "2.5"]

    def add(kind: str, mid: str, rows: list[list[str]], expect: str, truth: dict) -> None:
        feed.append({"id": mid, "kind": kind, "raw": hl7.build(rows), "expect_ack": expect, "truth": truth})

    ctrl = 0
    for pat in p.patients[-3:]:
        ctrl += 1
        add("ADT^A04", f"{p.prefix}-{ctrl:03d}", [msh("ADT", "A04", ctrl), _seg("EVN", {1: "A04", 2: "202612210750"}), pid_seg(pat), *ins_segs(pat)], "AA",
            {"mrn": pat.mrn, "member_id": pat.member_id})
    for a in appts:
        ctrl += 1
        pat, prov, atype = pat_by[a["mrn"]], prov_by[a["provider"]], p.type(a["type"])
        end = a["start_local"] + timedelta(minutes=a["minutes"])
        rows = [msh("SIU", "S12", ctrl),
                _seg("SCH", {1: f"PL{ctrl:04d}", 2: a["filler"], 7: f"{a['code']}^{atype.name}^L", 11: f"^^{a['minutes']}^{_fmt_ts(a['start_local'], p.ts_style)}^{_fmt_ts(end, p.ts_style)}",
                             25: "Booked"}),
                pid_seg(pat), _seg("PV1", {1: "1", 2: "O", 3: f"{p.prefix}-CLINIC"}), *ins_segs(pat),
                _seg("NTE", {1: "1", 3: notes[ctrl % len(notes)]}) if notes[ctrl % len(notes)] else _seg("NTE", {1: "1", 3: "No special notes"}),
                _seg("AIS", {1: "1", 2: "A", 3: f"{a['code']}^{atype.name}^L", 4: _fmt_ts(a["start_local"], p.ts_style), 7: str(a["minutes"]), 8: "min"}),
                _seg("AIP", {1: "1", 2: "A", 3: f"{prov.id}^{prov.family}^{prov.given}^^^^MD", 4: "PRIMARY"})]
        add("SIU^S12", f"{p.prefix}-{ctrl:03d}", rows, "AA",
            {"mrn": pat.mrn, "start_utc": a["start_utc"].isoformat().replace("+00:00", "Z"), "type": a["type"], "provider": prov.id, "member_id": pat.member_id,
             "filler": a["filler"], "status": "booked", "minutes": a["minutes"]})
    for a in appts[3:5]:
        ctrl += 1
        pat, prov, atype = pat_by[a["mrn"]], prov_by[a["provider"]], p.type(a["type"])
        end = a["start_local"] + timedelta(minutes=a["minutes"])
        rows = [msh("SIU", "S15", ctrl),
                _seg("SCH", {1: f"PL{ctrl:04d}", 2: a["filler"], 7: f"{a['code']}^{atype.name}^L", 11: f"^^{a['minutes']}^{_fmt_ts(a['start_local'], p.ts_style)}^{_fmt_ts(end, p.ts_style)}",
                             25: "Cancelled"}),
                pid_seg(pat), *ins_segs(pat), _seg("AIS", {1: "1", 3: f"{a['code']}^{atype.name}^L"}), _seg("AIP", {1: "1", 3: f"{prov.id}^{prov.family}^{prov.given}^^^^MD"})]
        add("SIU^S15", f"{p.prefix}-{ctrl:03d}", rows, "AA", {"mrn": pat.mrn, "filler": a["filler"], "status": "cancelled", "member_id": pat.member_id,
                                                              "start_utc": a["start_utc"].isoformat().replace("+00:00", "Z"), "type": a["type"], "provider": prov.id, "minutes": a["minutes"]})
    ctrl += 1
    bad = appts[7]
    pat, prov, atype = pat_by[bad["mrn"]], prov_by[bad["provider"]], p.type(bad["type"])
    add("SIU^S12", f"{p.prefix}-{ctrl:03d}", [msh("SIU", "S12", ctrl), _seg("SCH", {1: f"PL{ctrl:04d}", 2: "", 11: "^^20^"}), pid_seg(pat), _seg("AIS", {1: "1", 3: "?"})], "AE", {"malformed": True})
    ctrl += 1
    add("ORU^R01", f"{p.prefix}-{ctrl:03d}", [msh("ORU", "R01", ctrl), pid_seg(p.patients[0]), _seg("OBR", {1: "1", 4: "CBC^Complete blood count"})], "AR", {"unsupported": True})
    p.feed = feed
    assert tz


@lru_cache(maxsize=1)
def all_practices() -> dict[str, Practice]:
    out = {}
    for seed, p in enumerate(_practices(), start=1):
        _build_world(p, seed)
        out[p.id] = p
    return out


def get(pid: str) -> Practice:
    return all_practices()[pid]
