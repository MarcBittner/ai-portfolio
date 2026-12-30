"""Identity match proof test on invented records. The SQL returned to the page is the SQL that runs."""
import random
import sqlite3
from functools import lru_cache

FIRST = ["Ana", "Ben", "Cara", "Dev", "Eli", "Fay", "Gus", "Hana", "Ian", "Jo",
         "Kai", "Lea", "Max", "Nia", "Omar", "Pia", "Raj", "Sol", "Tess", "Uma"]
LAST = ["Alder", "Birch", "Cedar", "Dune", "Elm", "Fjord", "Grove", "Heath", "Isle", "Juniper",
        "Knoll", "Larch", "Moss", "Nettle", "Oak", "Pine"]


def _digits(col: str) -> str:
    for ch in ("-", " ", "(", ")", "+"):
        col = f"replace({col},'{ch}','')"
    return f"substr({col},-10)"


RULES = {
    "email": ("Same email address",
              "c.email <> '' AND lower(trim(c.email)) = lower(trim(p.email))"),
    "phone_name": ("Same phone and first initial",
                   (f"c.phone <> '' AND p.phone <> '' AND {_digits('c.phone')} = {_digits('p.phone')}\n"
                    "       AND substr(lower(c.first),1,1) = substr(lower(p.first),1,1)")),
    "phone": ("Same phone number",
              f"c.phone <> '' AND p.phone <> '' AND {_digits('c.phone')} = {_digits('p.phone')}"),
    "name_zip": ("Same full name and ZIP",
                 "lower(c.first) = lower(p.first) AND lower(c.last) = lower(p.last) AND c.zip = p.zip"),
    "initial_zip": ("Same last name, first initial and ZIP",
                    ("substr(lower(c.first),1,1) = substr(lower(p.first),1,1)\n"
                     "       AND lower(c.last) = lower(p.last) AND c.zip = p.zip")),
}
DEFAULT_RULES = ["email", "phone_name"]


def records(seed: int = 7):
    """Client CRM rows and partner rows. The last column of each is the true person, hidden from the rules."""
    r = random.Random(seed)
    people = []
    for i in range(600):
        if i and r.random() < 0.18:
            home = people[r.randrange(len(people))]
            first = home[0] if r.random() < 0.02 else r.choice(FIRST)
            last, phone, zipc = home[1], home[3], home[4]
        else:
            first, last = r.choice(FIRST), r.choice(LAST)
            phone, zipc = f"555{r.randrange(10**7):07d}", f"{r.randrange(10000, 10060)}"
        people.append((first, last, f"{first}.{last}{i}@example.com".lower(), phone, zipc))
    crm, partner = [], []
    for i, (first, last, email, phone, zipc) in enumerate(people):
        if i < 500:
            crm.append((i, first, last, email if r.random() < 0.85 else "",
                        phone if r.random() < 0.8 else "", zipc, i))
        if i >= 500 or r.random() < 0.78:
            mail = email if r.random() < 0.68 else ("" if r.random() < 0.5 else f"alt{i}@example.org")
            if r.random() < 0.3:
                mail = mail.upper()
            tel = f"({phone[:3]}) {phone[3:6]}-{phone[6:]}" if r.random() < 0.75 else ""
            name = first[0] if r.random() < 0.12 else first
            zipc2 = zipc if r.random() < 0.88 else f"{r.randrange(10000, 10060)}"
            partner.append((10000 + i, name, last, mail, tel, zipc2, i))
    return crm, partner


def sql(rules: list[str]) -> str:
    parts = [f"  -- {RULES[k][0]}\n  SELECT c.id AS crm_id, p.id AS partner_id\n  FROM crm c JOIN partner p\n"
             f"    ON {RULES[k][1]}" for k in RULES if k in rules]
    return "WITH pairs AS (\n" + "\n  UNION\n".join(parts) + "\n)\nSELECT crm_id, partner_id FROM pairs"


@lru_cache(maxsize=64)
def _run(rules: tuple[str, ...]):
    crm, partner = records()
    db = sqlite3.connect(":memory:")
    for name, rows in (("crm", crm), ("partner", partner)):
        db.execute(f"CREATE TABLE {name} (id INTEGER PRIMARY KEY, first, last, email, phone, zip, person)")
        db.executemany(f"INSERT INTO {name} VALUES (?,?,?,?,?,?,?)", rows)
    query = sql(list(rules))
    pairs = db.execute(query).fetchall()
    wrong = db.execute(
        f"SELECT c.first, c.last, c.zip, p.first, p.last, p.zip FROM ({query}) m "
        "JOIN crm c ON c.id = m.crm_id JOIN partner p ON p.id = m.partner_id WHERE c.person <> p.person "
        "ORDER BY c.id, p.id LIMIT 4").fetchall()
    right = db.execute(
        f"SELECT count(*) FROM ({query}) m JOIN crm c ON c.id = m.crm_id "
        "JOIN partner p ON p.id = m.partner_id WHERE c.person = p.person").fetchone()[0]
    db.close()
    return len(crm), len({a for a, _ in pairs}), len(pairs), right, wrong


def proof(rules: list[str], target: float) -> dict:
    total, covered, pairs, right, wrong = _run(tuple(k for k in RULES if k in rules))
    precision = round(100 * right / pairs, 1) if pairs else 0.0
    return {
        "records": total, "matched": covered, "pairs": pairs, "wrong_pairs": pairs - right,
        "coverage": round(100 * covered / total, 1), "precision": precision, "target": target,
        "passes": pairs > 0 and precision >= target,
        "examples": [{"client": f"{a} {b}, {c}", "partner": f"{d} {e}, {f}"} for a, b, c, d, e, f in wrong],
        "sql": sql(rules),
    }
