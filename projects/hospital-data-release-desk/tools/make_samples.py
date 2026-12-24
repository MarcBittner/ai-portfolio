"""Writes the three invented hospitals under src/releasedesk/samples. Same seed, same files."""

import csv
import io
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from releasedesk.desk import write_manifest  # noqa: E402

FIRST = ("Adela Bertil Corin Dalia Edmund Farida Gideon Hester Ivo Jolanta Kester Leonie Marek Nerys Orson Petra "
         "Quentin Rosalind Stellan Tamsin Ulrich Verity Wendell Xenia Yorick Zelda Ambrose Beatrix Cedric Dorothea").split()
LAST = ("Abernall Brackwater Cobbledick Dunmorrow Eastlake Fennimore Garrowby Hollinshed Inglethorp Jessamy "
        "Kettlewell Lovelock Marchbank Netherby Oakenfull Penhallow Quillfeather Ravenscar Silverthorne Tattersby "
        "Underhill Vanterpool Whitlocke Yellowlees Zimmerlin Applegarth Birkenshaw Cholmley Drinkwater Entwhistle").split()
DRUGS = ["osimertinib", "pemetrexed", "carboplatin", "pembrolizumab", "docetaxel"]
OTHER = ["C50.911", "C18.7", "C61", "C64.2"]
ZIPS = ["60614", "60637", "61820", "61101", "03601", "05901", "62701"]
FIELDS = {
    "patients": ["birth_date", "sex", "zip"], "diagnoses": ["icd10", "diagnosis_date"],
    "treatments": ["drug", "start_date"], "labs": ["test_code", "value", "unit", "collected_date"],
    "notes": ["note_id", "note_type", "note_date", "text"],
}


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def us(day):
    return day.strftime("%m/%d/%Y")


def people(rng, n, first_key):
    names = rng.sample([(f, s) for f in FIRST for s in LAST], n)
    out = []
    for i, (first, last) in enumerate(names):
        lung = rng.random() < 0.8
        dx = date(2024, 1, 8) + timedelta(days=rng.randrange(420))
        age = rng.choice([*range(46, 76)] * 5 + [*range(76, 95)])
        out.append({
            "key": str(first_key + i * 7), "first": first, "last": last, "sex": rng.choice("FM"),
            "born": dx - timedelta(days=int(age * 365.25) + rng.randrange(20, 330)), "zip": rng.choice(ZIPS),
            "code": rng.choice(["C34.11", "C34.12", "C34.31", "C34.90"]) if lung else rng.choice(OTHER), "dx": dx,
            "tx": dx + timedelta(days=rng.choice([*range(10, 42)] * 4 + [*range(43, 90)])) if rng.random() < 0.93
            else None,
            "hgb": round(min(max(rng.gauss(11.4, 1.6), 6.8), 16.5), 1), "ecog": rng.choice([0, 0, 1, 1, 1, 1, 1, 2, 2, 3]),
            "has_ecog": rng.random() < 0.88,
        })
    return out


def note_text(rng, p, seen, named):
    who = rng.choice([f"{p['first']} {p['last']}", f"Pt {p['last']}, {p['first']}",
                      f"{'Ms' if p['sex'] == 'F' else 'Mr'}. {p['last']}"]) if named else "Patient"
    ecog = rng.choice([f"ECOG {p['ecog']}.", f"ECOG PS: {p['ecog']}.", f"ECOG performance status of {p['ecog']}."])
    lines = [rng.choice([f"{who} seen in clinic on {us(seen)}.", f"{who} here for follow-up."])]
    lines.append(rng.choice(["Tolerating treatment planning visits.", "Cough stable, no hemoptysis.",
                             "Appetite fair, weight stable.", "Imaging reviewed with the patient."]))
    lines.append(ecog if p["has_ecog"] else "Performance status not documented today.")
    if named and rng.random() < 0.3:
        lines.append(rng.choice([f"MRN {p['key']} verified.", f"Call back at 312-555-01{rng.randrange(10, 99)}.",
                                 f"Daughter {rng.choice(FIRST)} present.", f"CT chest {p['dx'].strftime('%B %-d, %Y')} reviewed."]))
    return " ".join(lines)


def delivery(rng, folk, key, named=True):
    files = {n: [] for n in FIELDS}
    for i, p in enumerate(folk):
        who = {key: p["key"]}
        names = {"first_name": p["first"], "last_name": p["last"]} if named else {}
        files["patients"].append({**who, **names, "birth_date": p["born"], "sex": p["sex"], "zip": p["zip"]})
        files["diagnoses"].append({**who, "icd10": p["code"], "diagnosis_date": p["dx"]})
        if p["tx"]:
            files["treatments"].append({**who, "drug": rng.choice(DRUGS), "start_date": p["tx"]})
        for days, drift in ((3, 0.6), (9, 0.0)):
            files["labs"].append({**who, "test_code": "HGB", "value": round(p["hgb"] + drift, 1), "unit": "g/dL",
                                  "collected_date": p["dx"] + timedelta(days=days)})
        seen = p["dx"] + timedelta(days=rng.randrange(5, 10))
        files["notes"].append({"note_id": f"N{1000 + i}", **who, "note_type": "progress", "department": "Oncology",
                               "note_date": seen, "text": note_text(rng, p, seen, named)})
        if rng.random() < 0.3:
            files["notes"].append({"note_id": f"N{5000 + i}", **who, "note_type": "pathology", "department": "Pathology",
                                   "note_date": p["dx"], "text": f"Specimen received {us(p['dx'])}. Adenocarcinoma, "
                                   "TTF-1 positive. Margins free."})
    return files


def terraform(name, days, old, sse="aws:kms", download="DISABLED", log_days=None):
    noncurrent = f"\n    noncurrent_version_expiration {{\n      noncurrent_days = {old}\n    }}" if old else ""
    key = "\n      kms_master_key_id = aws_kms_key.landing.arn" if sse == "aws:kms" else ""
    pad = "     " if key else " "
    logs = f"""
resource "aws_s3_bucket_lifecycle_configuration" "access_logs" {{
  bucket = aws_s3_bucket.access_logs.id
  rule {{
    id     = "trim-logs"
    status = "Enabled"
    filter {{}}
    expiration {{
      days = {log_days}
    }}
  }}
}}
""" if log_days else ""
    return f"""# Landing zone for {name}

variable "region" {{
  type    = string
  default = "us-east-1"
}}

provider "aws" {{
  region = var.region
}}

resource "aws_kms_key" "landing" {{
  description         = "Raw hospital files"
  enable_key_rotation = true
}}

resource "aws_s3_bucket" "raw" {{
  bucket_prefix = "landing-raw-"
  tags = {{
    zone = "landing"
  }}
}}

resource "aws_s3_bucket" "access_logs" {{
  bucket_prefix = "landing-access-logs-"
}}

resource "aws_s3_bucket_versioning" "raw" {{
  bucket = aws_s3_bucket.raw.id
  versioning_configuration {{
    status = "Enabled"
  }}
}}

resource "aws_s3_bucket_server_side_encryption_configuration" "raw" {{
  bucket = aws_s3_bucket.raw.id
  rule {{
    apply_server_side_encryption_by_default {{
      sse_algorithm{pad}= "{sse}"{key}
    }}
  }}
}}

resource "aws_s3_bucket_lifecycle_configuration" "raw" {{
  bucket = aws_s3_bucket.raw.id
  rule {{
    id     = "delete-raw"
    status = "Enabled"
    filter {{}}
    expiration {{
      days = {days}
    }}{noncurrent}
  }}
}}

resource "aws_s3_bucket_logging" "raw" {{
  bucket        = aws_s3_bucket.raw.id
  target_bucket = aws_s3_bucket.access_logs.id
  target_prefix = "raw/"
}}
{logs}
resource "aws_s3_bucket_public_access_block" "raw" {{
  bucket                  = aws_s3_bucket.raw.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}}

resource "aws_appstream_stack" "research_desktop" {{
  name = "research-desktop"
  user_settings {{
    action     = "CLIPBOARD_COPY_FROM_LOCAL_DEVICE"
    permission = "ENABLED"
  }}
  user_settings {{
    action     = "CLIPBOARD_COPY_TO_LOCAL_DEVICE"
    permission = "DISABLED"
  }}
  user_settings {{
    action     = "FILE_DOWNLOAD"
    permission = "{download}"
  }}
  user_settings {{
    action     = "PRINTING_TO_LOCAL_DEVICE"
    permission = "DISABLED"
  }}
}}
"""


def agreement(name, purpose, level, by, dates, fields, notes, part2, retention, logs, smallest):
    parts = [f"""# Data use agreement: {name}

2.1 {level}
2.2 {by}
"""]
    if dates:
        parts.append(f"2.3 {dates}\n")
    parts.append(f"2.4 {purpose}\n\n3.1 Agreed fields: {', '.join(fields)}.\n")
    if notes:
        parts.append(f"3.2 Clinical notes are covered for these note types only: {', '.join(notes)}.\n")
    parts.append(f"""3.3 Records of the {part2} fall under 42 CFR Part 2 and are not part of this agreement.

4.1 Data is stored and processed in the region us-east-1 only.
4.2 The Recipient deletes every copy of the raw files within {retention} days of receipt.
4.3 The Recipient keeps a log of every access to the raw files for at least {logs} days.
4.4 Raw files are encrypted at rest with a customer-managed key.
4.5 No data may be copied to a local device.

5.1 The Recipient does not report any group of fewer than {smallest} patients.
""")
    return "".join(parts)


def terms(level, by, dates, fields, landing, notes, part2, retention, logs, smallest):
    lines = [f'release_level: {{clause: "2.1", value: {level}}}', f'deidentified_by: {{clause: "2.2", value: {by}}}']
    if dates:
        lines.append(f'dates: {{clause: "2.3", value: {dates}}}')
    lines += ["fields:", '  clause: "3.1"', "  value:"]
    lines += [f"    {n}: [{', '.join(c)}]" for n, c in fields.items()]
    lines.append(f"  landing_only: [{', '.join(landing)}]")
    if notes:
        lines.append(f'note_types: {{clause: "3.2", value: [{", ".join(notes)}]}}')
    lines += [f'part2_departments: {{clause: "3.3", value: [{part2}]}}', 'regions: {clause: "4.1", value: [us-east-1]}',
              f'raw_retention_days: {{clause: "4.2", value: {retention}}}',
              f'access_log_days: {{clause: "4.3", value: {logs}}}',
              'encryption: {clause: "4.4", value: customer_managed_key}',
              'local_copies: {clause: "4.5", value: forbidden}', f'min_cell: {{clause: "5.1", value: {smallest}}}']
    return "\n".join(lines) + "\n"


PURPOSE = "The data is used for a feasibility count and for research on lung cancer treatment."
BY_US = "The Recipient removes direct identifiers in its landing zone before any research use."
LIMITED = "The Hospital discloses a limited data set as defined in 45 CFR 164.514(e)."
LANDING = ["mrn", "first_name", "last_name", "department"]


def write(slug, name, files, texts, folder=""):
    where = ROOT / "src/releasedesk/samples" / slug / folder
    where.mkdir(parents=True, exist_ok=True)
    for file, text in [*texts.items(), *((f"{n}.csv", t) for n, t in files.items())]:
        (where / file).write_text(text)


def every(fields, landing):
    return [*dict.fromkeys(c for cols in fields.values() for c in cols), *landing]


def lakemoor():
    rng = random.Random(41)
    name, part2 = "Lakemoor Regional", "Harbor Recovery Program"
    folk = people(rng, 236, 40021837)
    rows = delivery(rng, folk, "mrn")
    for row in rows["patients"]:
        row["phone"] = f"312-555-01{rng.randrange(10, 99)}"
    # One lab feed writes g/L under the label g/dL.
    for row in rows["labs"][300:392]:
        row["value"] = round(row["value"] * 10)
    good = [i for i, p in enumerate(folk) if p["code"].startswith("C34") and p["tx"] and (p["tx"] - p["dx"]).days < 42
            and p["has_ecog"] and p["ecog"] < 2 and p["hgb"] >= 9 and (p["dx"] - p["born"]).days < 74 * 365]
    notes = {n["note_id"]: n for n in rows["notes"]}
    blurred = next(i for i in good if "i" in folk[i]["last"])
    split = next(i for i in good if i > blurred)
    a, b = folk[blurred], folk[split]
    one, two = notes[f"N{1000 + blurred}"], notes[f"N{1000 + split}"]
    one["text"] = (f"[scanned] {a['last'].replace('i', '1')} seen in clinic. Cough stable. "
                   f"ECOG {a['ecog']}.")
    two["text"] = f"[scanned] Chart {b['key'][:4]} {b['key'][4:]}. Weight stable. ECOG {b['ecog']}."
    for i, (kind, dep) in enumerate([("psychotherapy", "Behavioral Health")] * 4 + [("progress", part2)] * 9
                                    + [("nursing", "Oncology")] * 12):
        p = folk[60 + i * 3]
        rows["notes"].append({"note_id": f"N{8000 + i}", "mrn": p["key"], "note_type": kind, "department": dep,
                              "note_date": p["dx"] + timedelta(days=4), "text": "Session note." if i < 13 else
                              "Vitals taken. Resting."})
    for i in range(3):
        rows["notes"].append({"note_id": f"N{9000 + i}", "mrn": f"7700000{i}", "note_type": "progress",
                              "department": "Oncology", "note_date": date(2025, 2, 3), "text": "ECOG 1. Stable."})
    rows["diagnoses"][11]["diagnosis_date"] = "2024-02-31"
    fields = FIELDS
    files = {n: table(r) for n, r in rows.items()}
    shared = dict(part2=part2, retention=30, logs=365, smallest=11)
    write("lakemoor", name, files, {
        "agreement.md": agreement(name, PURPOSE, LIMITED, BY_US, "All dates are shifted by one fixed offset per patient "
                                  "before research use.", every(fields, LANDING), ["progress", "pathology"], **shared),
        "terms.yaml": terms("limited_data_set", "landing_zone", "shifted", fields, LANDING, ["progress", "pathology"],
                            **shared),
        "main.tf": terraform(name, 28, None, download="ENABLED"), "manifest.yaml": write_manifest(files)})


def tamsin():
    rng = random.Random(7)
    name, part2 = "Tamsin Valley Health", "Bridge Treatment Center"
    rows = delivery(rng, people(rng, 212, 58110203), "mrn")
    files = {n: table(r) for n, r in rows.items()}
    shared = dict(part2=part2, retention=45, logs=365, smallest=11)
    write("tamsin-valley", name, files, {
        "agreement.md": agreement(name, PURPOSE, "Only de-identified data under 45 CFR 164.514(b)(2) may be used for "
                                  "research.", BY_US, None, every(FIELDS, LANDING), ["progress", "pathology"], **shared),
        "terms.yaml": terms("deidentified", "landing_zone", None, FIELDS, LANDING, ["progress", "pathology"], **shared),
        "main.tf": terraform(name, 30, 7, sse="AES256", log_days=90), "manifest.yaml": write_manifest(files)})


def orrery():
    rng = random.Random(19)
    name, part2 = "Orrery County Medical", "Lantern Clinic"
    rows = delivery(rng, people(rng, 188, 90300411), "subject_id", named=False)
    whole = {n: table(r) for n, r in rows.items()}
    for row in rows["patients"]:
        row["phone"] = f"217-555-01{rng.randrange(10, 99)}"
    first = {**whole, "patients": table(rows["patients"]), "labs": whole["labs"][:len(whole["labs"]) * 3 // 5]}
    manifest = write_manifest({**whole, "patients": first["patients"]})
    fields = {n: c for n, c in FIELDS.items() if n != "notes"}
    landing = ["subject_id"]
    shared = dict(part2=part2, retention=30, logs=180, smallest=11)
    write("orrery-county", name, first, {
        "agreement.md": agreement(name, PURPOSE, LIMITED, "Direct identifiers are removed by the Hospital before "
                                  "transfer. Patients carry a study number.", "Actual dates may be used.",
                                  every(fields, landing), None, **shared),
        "terms.yaml": terms("limited_data_set", "hospital", "actual", fields, landing, None, **shared),
        "main.tf": terraform(name, 20, 5), "manifest.yaml": manifest})
    write("orrery-county", name, {n: whole[n] for n in ("patients", "labs")},
          {"manifest.yaml": write_manifest(whole)}, "resent")


if __name__ == "__main__":
    lakemoor()
    tamsin()
    orrery()
