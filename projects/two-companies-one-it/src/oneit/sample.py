"""An invented pair of clinic groups, dated from the Monday the visitor opens the app."""
import random
from datetime import date, datetime, time, timedelta

from .model import KEEP_ALL, Workspace
from .usage import read

STAFF = {"A": 128, "B": 108}
SITES = {
    "A": ["Alder Creek", "Birchfield", "Cobble Hill", "Dunmore", "Eastgate", "Fairlake", "Glenrock", "Hollis",
          "Ironwood", "Juniper", "Kestrel Park", "Larkspur", "Millbrook", "Cedar office"],
    "B": ["Northpoint", "Oakhaven", "Pinecrest", "Quarry Road", "Redfern", "Saltmarsh", "Thornbury", "Upland",
          "Vale Street", "Westbay", "Yarrow", "Harbor office"],
}

# id, name, side, function, a year, contract ends in days, notice, term, seats, clinics, MFA, patient data, BAA,
# records, archived, hours, wait, needs, repoint hours, status, notice
ROWS = [
    ("cloud-sign-in", "Cedar cloud sign-in", "A", "Sign-in", 18_400, 300, 60, 12, 128, 13, 1, 0, 0, 0, 0, 60, 14, "", 0),
    ("directory", "Harbor on-site directory", "B", "Sign-in", 46_800, 64, 60, 12, 108, 11, 0, 0, 0, 0, 0, 36, 7, "", 0),
    ("cedar-ehr", "Cedar health record", "A", "Health record", 212_000, 410, 180, 36, 96, 13, 1, 1, 1, 48_210, 0, 1_800,
     90, "", 24),
    ("harbor-ehr", "Harbor health record", "B", "Health record", 168_000, 520, 180, 36, 84, 11, 1, 1, 1, 36_904, 0,
     1_600, 90, "directory", 24),
    ("cedar-phones", "Cedar desk phones", "A", "Phones", 57_600, 53, 60, 12, 128, 13, 1, 1, 1, 6_120, 0, 40, 28,
     "", 0, "live", "sent"),
    ("harbor-phones", "Harbor cloud phones", "B", "Phones", 32_400, 280, 30, 12, 108, 11, 1, 1, 1, 5_310, 0, 60, 28,
     "", 6),
    ("cedar-mail", "Cedar mail and files", "A", "Mail and files", 30_700, 210, 30, 12, 128, 13, 1, 1, 1, 0, 0, 160, 14,
     "", 0),
    ("harbor-mail", "Harbor mail and files", "B", "Mail and files", 38_900, 164, 60, 12, 108, 11, 1, 1, 1, 21_460, 0, 90,
     14, "", 8),
    ("cedar-devices", "Cedar laptop management", "A", "Laptop management", 12_300, 190, 30, 12, 128, 13, 1, 0, 0, 0, 0,
     90, 0, "", 0),
    ("harbor-devices", "Harbor laptop management", "B", "Laptop management", 19_400, 131, 30, 12, 108, 11, 1, 0, 0, 0,
     0, 70, 0, "directory", 10),
    ("cedar-remote", "Cedar app access", "A", "Remote access", 15_400, 240, 30, 12, 128, 13, 1, 0, 0, 0, 0, 40, 0, "", 0),
    ("harbor-vpn", "Harbor clinic VPN", "B", "Remote access", 22_600, 150, 60, 12, 74, 11, 0, 0, 0, 0, 0, 44, 0,
     "directory", 12),
    ("cedar-desk", "Cedar chat service desk", "A", "Help desk", 14_800, 260, 30, 12, 128, 13, 1, 0, 0, 0, 0, 20, 0, "", 0),
    ("harbor-tickets", "Harbor ticket queue", "B", "Help desk", 16_200, 85, 30, 12, 108, 11, 1, 0, 0, 0, 0, 12, 0, "", 0),
    ("cedar-fax", "Cedar cloud fax", "A", "Fax", 7_200, 230, 30, 12, 40, 13, 1, 1, 1, 0, 0, 30, 0, "", 0),
    ("harbor-fax", "Harbor fax server", "B", "Fax", 9_600, 40, 14, 12, 34, 11, 0, 1, 1, 18_260, 17_848, 24, 0, "", 0,
     "moved"),
    ("cedar-guard", "Cedar endpoint protection", "A", "Endpoint protection", 21_500, 330, 60, 12, 140, 13, 1, 0, 0, 0, 0,
     30, 0, "", 0),
    ("harbor-guard", "Harbor endpoint protection", "B", "Endpoint protection", 24_300, 108, 60, 12, 112, 11, 1, 0, 0, 0,
     0, 24, 0, "", 0),
    ("cedar-chat", "Cedar chat", "A", "Staff chat", 16_900, 270, 30, 12, 128, 13, 1, 1, 1, 0, 0, 20, 0, "", 0),
    ("harbor-chat", "Harbor text app", "B", "Staff chat", 6_500, 24, 45, 12, 61, 11, 0, 1, 0, 9_400, 0, 10, 0, "", 0),
]
IN_USE = {
    "cloud-sign-in": 126, "directory": 104, "cedar-ehr": 91, "harbor-ehr": 80, "cedar-phones": 117,
    "harbor-phones": 101, "cedar-mail": 127, "harbor-mail": 105, "harbor-vpn": 41, "cedar-remote": 88,
    "cedar-desk": 74, "harbor-tickets": 38, "cedar-chat": 122, "harbor-chat": 57, "cedar-fax": 33,
}
UNLISTED = ("Visit notes transcriber", 7)


def week_for(today: date) -> date:
    """This week's Monday, or on a weekend the next one: the sample letter is due on a Friday."""
    return today + timedelta(7 - today.weekday() if today.weekday() > 4 else -today.weekday())


def workspace(as_of: date | None = None) -> Workspace:
    monday = as_of or week_for(date.today())
    systems = []
    for r in ROWS:
        systems.append({
            "id": r[0], "name": r[1], "side": r[2], "function": r[3], "annual_cost": r[4],
            "contract_end": monday + timedelta(r[5]), "notice_days": r[6], "term_months": r[7], "seats": r[8],
            "clinics": r[9], "mfa": bool(r[10]), "patient_data": bool(r[11]), "baa": bool(r[12]), "records": r[13],
            "records_archived": r[14], "move_hours": r[15], "wait_days": r[16], "needs": r[17].split(),
            "repoint_hours": r[18], "status": r[19] if len(r) > 19 else "live",
            "notice": r[20] if len(r) > 20 else "none"})
    ws = Workspace.model_validate({
        "as_of": monday, "name_a": "Cedar", "name_b": "Harbor", "headcount": 236, "team_hours": 40,
        "decisions": {"Health record": KEEP_ALL}, "systems": systems})
    ws.sign_ins, _ = read(ws, sign_in_csv(ws))
    return ws


def sign_in_csv(ws: Workspace) -> str:
    rng = random.Random(144)
    names = {s.id: s.name for s in ws.systems}
    sides = {s.id: s.side for s in ws.systems}
    lines = ["system,person,clinic,signed_in_at"]

    def add(system: str, side: str, n: int, days_ago: int, at: time) -> None:
        sites = SITES[side]
        stamp = datetime.combine(ws.as_of - timedelta(days_ago), at)
        lines.append(f"{system},{'ce' if side == 'A' else 'ha'}-{n + 1:03},{sites[n % len(sites)]},{stamp:%Y-%m-%dT%H:%M}")

    # The fax server was marked as moved, and one clinic never heard.
    for n, ago, at in ((14, 3, time(6, 52)), (14, 6, time(6, 49)), (26, 5, time(7, 6))):
        add(names["harbor-fax"], "B", n, ago, at)
    for sid, users in IN_USE.items():
        for n in rng.sample(range(STAFF[sides[sid]]), users):
            add(names[sid], sides[sid], n, rng.randrange(1, 28), time(rng.choice([6, 7, 7, 8, 9, 13]), rng.randrange(60)))
    for n in range(UNLISTED[1]):
        add(UNLISTED[0], "B", n * 12 + n % 3, 2 + n, time(8, 10 + n))
    return "\n".join(lines) + "\n"
