"""An invented clinic's first day with a scribe tool: Monday 11 January 2027, Los Angeles time."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .engine import Settings

ZONE = "America/Los_Angeles"
DAY_ONE = Settings(visit_field="PV1-19", clinician_field="PV1-7", no_pick="nearest", window=45, zone=ZONE)

RUIZ, LOWE, BANERJEE, AMES = ("P1001", "Ruiz", "Mara"), ("P1002", "Lowe", "Ines"), ("P1003", "Banerjee", "Tariq"), ("P1004", "Ames", "Colette")

# slot, clinician, mrn, name, account, recording start, minutes, picked ("" = nobody picked a patient), signed, note
PLAN = [
    ("0830", RUIZ, "40011", "Ortega^Lena", "50211", "0834", 14, "40011", "", "Cough for 2 weeks & no fever. Chest clear."),
    ("0900", RUIZ, "40012", "Whitlock^Amos", "50212", "0903", 12, "40012", "", "Blood pressure 128/82 | continue same dose."),
    ("0930", RUIZ, "40013", "Farrow^June", "50213", "0941", 15, "", "", "New knee pain after a fall. X-ray ordered."),
    ("1000", RUIZ, "40014", "Nakagawa^Emi", "50214", "1012", 13, "40014", "", "Migraine diary reviewed."),
    ("1100", RUIZ, "40016", "Bellamy^Otis", "50216", "1105", 16, "40016", "", "Diabetes check. Foot exam normal."),
    ("1130", RUIZ, "40017", "Sandoval^Ruth", "50217", "1134", 11, "40016", "", "Thyroid dose raised. Repeat labs in 6 weeks."),
    ("1300", RUIZ, "40018", "Keene^Martin", "50218", "1302", 10, "40018", "", "Ear infection, left side."),
    ("1330", RUIZ, "40019", "Abara^Chidi", "50219", "1322", 12, "", "", "Arrived early. Shoulder strain, rest and ice."),
    ("0845", LOWE, "40021", "Pruitt^Dana", "50221", "0847", 12, "40021", "", "Rash on both arms. Cream prescribed."),
    ("0915", LOWE, "40022", "Voss^Henrik", "50222", "0918", 14, "40022", "", "Sore throat. Rapid test negative."),
    ("0945", LOWE, "40023", "Tran^Bao", "50223", "0950", 13, "40023", "", "Asthma plan reviewed."),
    ("1015", LOWE, "40024", "Mercer^Gail", "50224", "1019", 15, "40024", "", "Wound check. Healing well."),
    ("1115", LOWE, "40025", "Olsen^Pia", "50225", "1116", 12, "40025", "", "Travel vaccines discussed."),
    ("1315", LOWE, "40026", "Dube^Simon", "50226", "1318", 11, "40026", "", "Back pain for 3 days. Stretching advised."),
    ("0800", BANERJEE, "40031", "Castell^Nora", "50311", "0802", 30, "40031", "", "Session 2 of 6. Knee bends to 95 degrees."),
    ("0900", BANERJEE, "40032", "Yoder^Glen", "50312", "0901", 31, "40032", "", "First session. Ankle exercises shown."),
    ("1000", BANERJEE, "40033", "Imani^Zola", "50313", "1002", 29, "40033", "", "First session. Neck stretches shown."),
    ("1100", BANERJEE, "40034", "Hartley^Roy", "50314", "1103", 30, "40034", "yes", "Session 4 of 8. Walks without a stick."),
    ("1300", BANERJEE, "40035", "Quist^Maren", "50315", "1304", 28, "40035", "", "First session. Wrist splint fitted."),
    ("1400", BANERJEE, "40036", "Lindqvist^Per", "50316", "1405", 30, "", "", "Session 3 of 6. Hip strength improving."),
    ("0900", AMES, "40041", "Rahimi^Sara", "50411", "0904", 15, "40041", "", "Annual visit. Labs ordered."),
    ("0920", AMES, "40042", "Boone^Calvin", "50412", "0931", 16, "40042", "", "Cholesterol reviewed. Diet plan given."),
    ("0940", AMES, "40043", "Ivers^Petra", "50413", "0958", 20, "40043", "", "Long visit. Chest pain last week, ECG normal."),
    ("1000", AMES, "40044", "Dorsey^Wade", "50414", "1031", 14, "", "", "Gout flare. Started treatment."),
    ("1020", AMES, "40045", "Moreau^Elise", "50415", "1049", 15, "40045", "", "Sleep problems. Referral placed."),
    ("1110", AMES, "40046", "Stroud^Kip", "50416", "1114", 12, "40046", "", "Walk-in. Cut on left hand, 3 stitches."),
    ("1300", AMES, "40047", "Galvan^Iris", "50417", "1302", 13, "39907", "", "Anemia follow-up. Iron continued."),
    ("1340", AMES, "40048", "Teague^Orin", "50418", "1343", 15, "40048", "", "Moved up from the afternoon. Flu recovering."),
]
WALK_IN = "40046"
OTHER_DATES = {"40031": ["20270104"], "40034": ["20270104", "20270118"], "40036": ["20270106", "20270118"]}  # rest of each therapy series


def _msg(event: str, sent: str, n: int, *segments: str) -> str:
    return "\n".join([f"MSH|^~\\&|EHR|JUNIPER|SCRIBE|JUNIPER|{sent}||{event}|M{n:04d}|T|2.5.1", *segments])


def _build() -> tuple[str, str, str]:
    feed, recs, visits = [], [], []

    def add(event, sent, *segments):
        feed.append((sent, _msg(event, sent, len(feed) + 1, *segments)))

    def pid(mrn, name, account):
        return f"PID|1||{mrn}^^^JUNIPER^MR||{name}" + "|" * 13 + account

    def pv1(doctor, account, arrived=""):
        return f"PV1|1|O|||||{'^'.join(doctor)}" + "|" * 12 + account + ("|" * 25 + arrived if arrived else "")

    def book(event, sent, visit, slot, who, mrn, name, account, placer=""):
        # The physician assistant's visits carry the supervising doctor in PV1-7.
        add(f"SIU^{event}", sent, f"SCH|{placer}|{visit}" + "|" * 9 + f"^^^{slot}", pid(mrn, name, account),
            pv1(RUIZ if who is LOWE else who, account), f"AIP|1||{'^'.join(who)}|||{slot}")

    number = 70100
    for slot, who, mrn, name, account, start, minutes, picked, signed, note in PLAN:
        rec = f"N{len(recs) + 1:02d}"
        for date in sorted([*OTHER_DATES.get(mrn, []), "20270111"]):
            number += 7
            at = date + slot
            today = date == "20270111"
            if mrn == WALK_IN:
                add("ADT^A04", "202701111108", pid(mrn, name, account), pv1(who, account, at))
            elif mrn == "40048":
                book("S12", "202701080915", number, "202701111430", who, mrn, name, account, "WEB-118")
                book("S13", "202701111005", number, at, who, mrn, name, account, "WEB-118")
            else:
                old = mrn == "40047"
                book("S12", "202701080900", number, at, who, "39907" if old else mrn, name, account, "WEB-102" if mrn == "40012" else "")
            visits.append(f"{number},{account},{mrn},{date[:4]}-{date[4:6]}-{date[6:]}T{slot[:2]}:{slot[2:]},{rec if today else ''}")
        begun = datetime.strptime("20270111" + start, "%Y%m%d%H%M").replace(tzinfo=ZoneInfo(ZONE))
        utc = begun.astimezone(ZoneInfo("UTC"))
        recs.append(f'{rec},{who[0]},{utc:%Y-%m-%dT%H:%M:%SZ},{minutes},{picked},{signed},"{note}"')
        if who is RUIZ:
            add("ADT^A04", (begun - timedelta(minutes=12)).strftime("%Y%m%d%H%M"), pid(mrn, name, account), pv1(who, account, "20270111" + slot))
    book("S12", "202701080900", 70090, "202701111030", RUIZ, "40015", "Lockhart^Vera", "50215")
    book("S15", "202701110812", 70090, "202701111030", RUIZ, "40015", "Lockhart^Vera", "50215")
    add("ADT^A40", "202701111240", pid("40047", "Galvan^Iris", "50417"), "MRG|39907^^^JUNIPER^MR")
    feed.sort(key=lambda x: x[0])
    return ("\n\n".join(t for _, t in feed),
            "recording_id,clinician_id,started_at,minutes,patient_mrn,signed,note\n" + "\n".join(recs),
            "visit_number,account_number,patient_mrn,start,recording_id\n" + "\n".join(visits))


FILES = _build()
