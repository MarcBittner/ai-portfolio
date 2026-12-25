"""An invented 30-person company about to leave Google Workspace."""

from dataclasses import dataclass

DOMAIN = "northfield.example"
MOVE_NIGHTS = ["Jan 12", "Jan 14", "Jan 19", "Jan 21", "Jan 26", "Jan 28", "Feb 2", "Feb 4", "Feb 9", "Feb 11"]


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    role: str
    status: str
    mfa: bool
    mail_gb: int
    drive_gb: int
    mail_items: int
    events: int
    files: int
    delegate_of: str = ""
    groups: tuple[str, ...] = ()

    @property
    def email(self) -> str:
        return f"{self.id}@{DOMAIN}"


ROLE_GROUPS = {
    "IT": {"all-staff", "it-admins", "vpn"},
    "Engineering": {"all-staff", "design-data", "vpn"},
    "Flight test": {"all-staff", "flight-logs", "vpn"},
    "Manufacturing": {"all-staff", "build-records"},
    "Finance": {"all-staff", "finance-ledger"},
    "People": {"all-staff", "hr-files"},
    "Operations": {"all-staff", "program-files"},
}

# id, name, role, status, mfa, mail GB, drive GB, mail items, events, files, delegate of, extra or missing groups
_ROWS = """
arivera|Alma Rivera|IT|active|1|18|40|21400|900|3100||
bchen|Bo Chen|IT|active|1|12|22|15800|610|1900||
cokafor|Chidi Okafor|Operations|active|1|44|65|52300|2100|4200||
dlarsen|Dana Larsen|Operations|active|1|9|11|10400|1500|800|cokafor|
efontaine|Eli Fontaine|Engineering|active|1|27|180|31000|1100|12600||
fhaddad|Farah Haddad|Engineering|active|1|63|95|74100|1300|8800||
gnovak|Goran Novak|Engineering|active|0|16|130|18200|700|9400||
hito|Hana Ito|Engineering|active|1|21|75|24600|950|5300||
imoreau|Ines Moreau|Engineering|active|1|14|60|16900|820|4100||+finance-ledger
jpatel|Jai Patel|Engineering|active|1|31|48|36500|1040|3900||
kwalsh|Kit Walsh|Flight test|active|1|11|210|12800|640|7600||
lmendez|Luz Mendez|Flight test|active|1|8|160|9700|580|5900||
mberg|Mats Berg|Flight test|active|0|7|90|8100|430|3300||
nadeyemi|Nia Adeyemi|Flight test|active|1|19|140|22000|760|6100||
orossi|Oto Rossi|Manufacturing|active|1|6|35|7200|390|2500||
pnguyen|Pim Nguyen|Manufacturing|active|1|5|28|6100|350|2100||+design-data
qsantos|Quin Santos|Manufacturing|active|0|4|18|4800|300|1400||
rkaur|Ravi Kaur|Manufacturing|active|1|10|52|11900|480|3700||
sdubois|Sol Dubois|Finance|active|1|36|44|41700|1250|5200||
tmwangi|Tau Mwangi|Finance|active|1|22|31|26300|990|3600||
ubrandt|Uma Brandt|Finance|active|1|17|19|19800|870|2200||+it-admins
vokoye|Vik Okoye|People|active|1|25|26|29400|1600|3000||
wsilva|Wen Silva|People|active|1|13|14|15100|1350|1700|vokoye|
xkovacs|Xan Kovacs|Operations|active|1|29|57|33800|1180|4400||
yhaines|Yael Haines|Operations|starter|0|0|0|0|0|0||-program-files
zortiz|Zia Ortiz|Operations|active|1|15|33|17400|720|2600||
dpark|Devi Park|Engineering|left|0|39|120|45200|0|7100||
mquinn|Mel Quinn|Finance|left|0|20|25|23000|0|2400||
rsoto|Rio Soto|Flight test|active|1|12|70|13900|520|3200||
tvale|Teo Vale|Engineering|active|1|23|88|27100|910|6400||
"""


def _person(line: str) -> Person:
    i, name, role, status, mfa, mail, drive, items, events, files, delegate, diff = line.split("|")
    groups = set(ROLE_GROUPS[role])
    for d in filter(None, diff.split(",")):
        (groups.add if d[0] == "+" else groups.discard)(d[1:])
    return Person(i, name, role, status, mfa == "1", int(mail), int(drive), int(items), int(events),
                  int(files), delegate, tuple(sorted(groups)))


PEOPLE = [_person(line) for line in _ROWS.strip().splitlines()]
BY_ID = {p.id: p for p in PEOPLE}

# Drive items and groups that need a decision before anything is copied.
ITEMS = [
    {"id": "f1", "kind": "script", "owner": "sdubois", "name": "Month-end close tracker (bound Apps Script)"},
    {"id": "f2", "kind": "script", "owner": "xkovacs", "name": "Parts request sheet (bound Apps Script)"},
    {"id": "f3", "kind": "form", "owner": "vokoye", "name": "New hire equipment request (Google Form)"},
    {"id": "f4", "kind": "file", "owner": "kwalsh", "name": 'Sortie 41: link loss "relay hop 2".csv'},
    {"id": "f5", "kind": "file", "owner": "efontaine", "name": "Wing spar test <rev C> results.xlsx"},
    {"id": "f6", "kind": "file", "owner": "tvale", "name": "Programs/" + "Airframe revision archive and supplier correspondence/" * 8 + "drawing.pdf"},
    {"id": "f7", "kind": "external", "owner": "cokafor", "name": "Customer delivery schedule, shared with a partner domain"},
    {"id": "f8", "kind": "external", "owner": "nadeyemi", "name": "Flight log folder, shared with a personal address"},
    {"id": "f9", "kind": "orphan", "owner": "dpark", "name": "Avionics design folder (7,100 files)"},
    {"id": "f10", "kind": "orphan", "owner": "mquinn", "name": "Vendor payment records"},
    {"id": "f11", "kind": "group", "owner": "arivera", "name": f"support@{DOMAIN} takes mail from outside the company"},
    {"id": "f12", "kind": "clash", "owner": "jpatel", "name": f"ops@{DOMAIN} is both a group and an alias of this user"},
]
