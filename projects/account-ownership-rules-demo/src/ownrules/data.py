"""Invented accounts and reps. No real company or person."""
import csv
import io

COLUMNS = ["id", "name", "parent", "region", "segment", "owner", "idle_days", "pipeline", "customer",
           "partner", "partner_deal_age"]

REPS = [
    {"name": "Avery", "region": "US", "segment": "Enterprise"},
    {"name": "Blake", "region": "US", "segment": "Enterprise"},
    {"name": "Casey", "region": "US", "segment": "Mid-Market"},
    {"name": "Devon", "region": "US", "segment": "Mid-Market"},
    {"name": "Elis", "region": "BR", "segment": "Enterprise"},
    {"name": "Fabi", "region": "BR", "segment": "Mid-Market"},
    {"name": "Gil", "region": "BR", "segment": "Mid-Market"},
    {"name": "Hana", "region": "MX", "segment": "Enterprise"},
    {"name": "Ivo", "region": "MX", "segment": "Mid-Market"},
    {"name": "Juno", "region": "MX", "segment": "Mid-Market"},
]

# id, name, parent, region, segment, owner, idle_days, pipeline, customer, partner, partner_deal_age
SAMPLE = """\
A01,Norvane Metals,,US,Enterprise,Avery,12,420000,no,,
A02,Norvane Castings Brasil,A01,BR,Enterprise,Elis,40,180000,no,,
A03,Norvane Forge Monterrey,A01,MX,Mid-Market,Ivo,135,60000,no,,
A04,Norvane Coatings,A01,US,Mid-Market,Casey,22,75000,no,,
A05,Kestrel Food Group,,US,Enterprise,Blake,5,310000,yes,,
A06,Kestrel Dairy,A05,US,Mid-Market,Devon,95,48000,no,,
A07,Kestrel Alimentos,A05,BR,Mid-Market,Fabi,18,90000,no,Orbita Integradores,30
A08,Halvard Paper,,US,Enterprise,Avery,210,0,no,,
A09,Cinder Ridge Cement,,US,Enterprise,Avery,75,150000,no,Summit Reliability,45
A10,Cinder Ridge Aggregates,A09,US,Mid-Market,Casey,160,0,no,,
A11,Pallas Automotive Parts,,MX,Enterprise,Hana,8,260000,no,,
A12,Pallas Estampados,A11,MX,Mid-Market,Juno,31,55000,no,Grupo Faro,200
A13,Pallas Plasticos,A11,MX,Mid-Market,Ivo,122,30000,no,,
A14,Serrado Mineracao,,BR,Enterprise,Elis,3,510000,yes,,
A15,Serrado Logistica,A14,BR,Mid-Market,Gil,64,42000,no,,
A16,Tidewell Chemicals,,US,Mid-Market,Casey,180,35000,no,,
A17,Brightloom Textiles,,US,Mid-Market,Casey,140,0,no,,
A18,Ostrom Packaging,,US,Mid-Market,Casey,101,22000,no,,
A19,Vela Sugar Mills,,BR,Mid-Market,Fabi,190,15000,no,Orbita Integradores,110
A20,Quarry Peak Glass,,US,Mid-Market,Devon,15,88000,no,Summit Reliability,20
A21,Lumen Cold Storage,,US,Mid-Market,Casey,45,64000,yes,,
A22,Ferrovia Parts,,BR,Mid-Market,Fabi,92,0,no,,
A23,Maravilla Bottling,,MX,Mid-Market,Ivo,170,27000,no,,
A24,Aldergate Steel,,US,Enterprise,Blake,130,95000,no,,
"""


class BadFile(ValueError):
    pass


def parse(text: str, limit: int = 500) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(text.strip())))
    if not rows:
        raise BadFile("The file has a header line but no accounts.")
    missing = [c for c in COLUMNS if c not in rows[0]]
    if missing:
        raise BadFile("Missing column: " + ", ".join(missing))
    if len(rows) > limit:
        raise BadFile(f"At most {limit} accounts.")
    accounts, seen = [], set()
    for line, r in enumerate(rows, start=2):
        a = {c: (r.get(c) or "").strip() for c in COLUMNS}
        if not a["id"] or a["id"] in seen:
            raise BadFile(f"Line {line}: id is empty or used twice.")
        seen.add(a["id"])
        for c in ("idle_days", "pipeline", "partner_deal_age"):
            raw = a[c] or "0"
            if not (raw.isascii() and raw.isdigit() and len(raw) <= 12):
                raise BadFile(f"Line {line}: {c} must be a whole number.")
            a[c] = int(raw)
        a["customer"] = a["customer"].lower() in ("yes", "true", "1")
        accounts.append(a)
    for a in accounts:
        if a["parent"] and a["parent"] not in seen:
            raise BadFile(f"Account {a['id']}: parent {a['parent']} is not in the file.")
    parents = {a["id"]: a["parent"] for a in accounts}
    for start in parents:
        walked, node = set(), start
        while node:
            if node in walked:
                raise BadFile(f"Account {start}: its parents form a loop.")
            walked.add(node)
            node = parents[node]
    return accounts


def sample_csv() -> str:
    return ",".join(COLUMNS) + "\n" + SAMPLE
