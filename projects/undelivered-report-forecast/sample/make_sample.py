"""Write the made-up sample: schedules, connectors, profiles, certificates and the partner table.

Real keys and certificates are made with openssl into sample/keys, which git ignores. Only the
public certificates are copied into the data files. Run from the project folder:

    python3 sample/make_sample.py && python3 sample/check_with_openssl.py
"""

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src/reportforecast/data"
KEYS = ROOT / "sample/keys"
NY, PHOENIX = "America/New_York", "America/Phoenix"

PARTNERS = "alder birch cedar dogwood elm fir hazel juniper linden".split()

# name, report, partner, cron, time zone, minutes until the one retry (0 = none)
JOBS = [
    ("inventory-count", "Inventory count", "birch", "cron(15 20 ? * MON-FRI *)", NY, 0),
    ("order-summary", "Order summary", "birch", "cron(0 18 ? * FRI *)", NY, 0),
    ("shipment-list", "Shipment list", "alder", "cron(0 15,21 * * ? *)", NY, 0),
    ("returns-file", "Returns file", "alder", "cron(30 22 * * ? *)", NY, 0),
    ("label-stock", "Label stock report", "alder", "cron(15 19 * * ? *)", NY, 0),
    ("stock-movement", "Stock movement", "cedar", "cron(0 7,19 * * ? *)", NY, 0),
    ("temperature-log", "Temperature log summary", "cedar", "cron(50 23 * * ? *)", NY, 30),
    ("price-list", "Price list", "dogwood", "cron(30 17 ? * MON-FRI *)", NY, 0),
    ("order-confirmations", "Order confirmations", "dogwood", "cron(45 19 * * ? *)", NY, 0),
    ("sales-totals", "Daily sales totals", "dogwood", "cron(45 21 * * ? *)", NY, 0),
    ("supply-forecast", "Supply forecast", "elm", "cron(30 21 ? * FRI *)", NY, 0),
    ("lot-list", "Lot list", "elm", "cron(30 19 ? * MON *)", NY, 0),
    ("batch-register-east", "Batch register, east site", "fir", "cron(30 2 ? * SUN *)", NY, 0),
    ("batch-register-west", "Batch register, west site", "fir", "cron(30 2 ? * SUN *)", PHOENIX, 0),
    ("cycle-count", "Cycle count", "hazel", "cron(45 20 ? * TUE *)", NY, 0),
    ("quarterly-quality", "Quarterly quality summary", "juniper", "cron(0 21 12 1,4,7,10 ? *)", NY, 0),
    ("supply-order", "Supply order", "linden", "cron(30 18 ? * SAT *)", NY, 0),
    ("monthly-usage", "Monthly usage totals", "linden", "cron(30 18 1 * ? *)", NY, 0),
]

# partner: day it loads our new certificate, how many of ours it can hold
LOADS = {
    "alder": ("2027-02-24", 2),
    "birch": ("2027-03-22", 2),
    "cedar": ("2027-03-16", 1),
    "dogwood": ("2027-03-02", 2),
    "elm": ("2027-03-05", 2),
    "fir": ("2027-03-10", 2),
    "hazel": ("2027-03-11", 2),
    "juniper": ("2027-03-01", 2),
    "linden": ("", 2),
}

# key, owner, usage, not before, not after, inactive date set by hand, attached to the profile
CERTS = [
    ("ours-old", "ours", "SIGNING", "2026-03-20T00:00:00", "2027-03-19T23:59:59", None, True),
    ("ours-new", "ours", "SIGNING", "2027-02-01T00:00:00", "2028-03-19T23:59:59", None, True),
    ("alder", "alder", "ENCRYPTION", "2026-07-01T00:00:00", "2028-06-30T23:59:59", None, True),
    ("alder-previous", "alder", "ENCRYPTION", "2024-07-01T00:00:00", "2026-12-31T23:59:59", None, False),
    ("birch", "birch", "ENCRYPTION", "2025-12-01T00:00:00", "2027-11-30T23:59:59", None, True),
    ("cedar", "cedar", "ENCRYPTION", "2026-01-15T00:00:00", "2028-01-15T23:59:59", None, True),
    ("dogwood", "dogwood", "ENCRYPTION", "2025-09-01T00:00:00", "2027-09-01T23:59:59", None, True),
    ("dogwood-next", "dogwood", "ENCRYPTION", "2027-02-01T00:00:00", "2029-02-01T23:59:59", None, True),
    ("elm", "elm", "ENCRYPTION", "2025-03-26T00:00:00", "2027-03-25T23:59:59", None, True),
    ("fir", "fir", "ENCRYPTION", "2025-03-24T00:00:00", "2027-03-23T23:59:59", None, True),
    ("fir-next", "fir", "ENCRYPTION", "2027-02-20T00:00:00", "2029-02-20T23:59:59", None, False),
    ("hazel", "hazel", "ENCRYPTION", "2026-05-01T00:00:00", "2028-05-01T23:59:59", "2027-03-29T23:59:59", True),
    ("juniper", "juniper", "ENCRYPTION", "2025-03-18T00:00:00", "2027-03-17T23:59:59", None, True),
    ("linden", "linden", "ENCRYPTION", "2025-12-31T00:00:00", "2027-12-31T23:59:59", None, True),
]

CONFIG = """[ca]
default_ca = d
[d]
database = {d}/index.txt
serial = {d}/serial
new_certs_dir = {d}
default_md = sha256
policy = p
unique_subject = no
[p]
commonName = supplied
[SIGNING]
basicConstraints = CA:FALSE
keyUsage = digitalSignature
[ENCRYPTION]
basicConstraints = CA:FALSE
keyUsage = keyEncipherment
"""


def run(*args):
    subprocess.run(args, check=True, capture_output=True, timeout=60)


def openssl_date(iso):
    return iso.replace("-", "").replace(":", "").replace("T", "") + "Z"


def make_certificate(key, owner, usage, not_before, not_after, tmp):
    name = "Example Pharmacy Group" if owner == "ours" else f"Partner {owner.title()}"
    key_file, cert_file, csr = KEYS / f"{key}.key", KEYS / f"{key}.pem", tmp / f"{key}.csr"
    run("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key_file),
        "-subj", f"/CN={name} {usage.lower()} {key}", "-out", str(csr))
    work = tmp / key
    work.mkdir()
    (work / "index.txt").write_text("")
    (work / "ca.cnf").write_text(CONFIG.format(d=work))
    run("openssl", "ca", "-config", str(work / "ca.cnf"), "-selfsign", "-batch", "-notext", "-rand_serial",
        "-keyfile", str(key_file), "-in", str(csr), "-extensions", usage,
        "-startdate", openssl_date(not_before), "-enddate", openssl_date(not_after), "-out", str(cert_file))
    return cert_file.read_text()


def aws_id(prefix, number):
    return f"{prefix}-{number:017x}"


def main():
    KEYS.mkdir(exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    certificates, ids = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        for number, (key, owner, usage, not_before, not_after, inactive, _) in enumerate(CERTS, 1):
            ids[key] = aws_id("cert", number)
            certificates.append({
                "CertificateId": ids[key],
                "Usage": usage,
                "Status": "INACTIVE" if not_after < "2027-03-08" else "ACTIVE",
                "Description": key,
                "Tags": [{"Key": "partner", "Value": owner}],
                "Certificate": make_certificate(key, owner, usage, not_before, not_after, Path(tmp)),
                "NotBeforeDate": not_before + "Z",
                "NotAfterDate": not_after + "Z",
                "ActiveDate": not_before + "Z",
                "InactiveDate": (inactive or not_after) + "Z",
            })

    profiles = [
        {"ProfileId": aws_id("p", 1), "ProfileType": "LOCAL", "As2Id": "EXAMPLE-PHARMACY-GROUP",
         "Name": "ours-old", "CertificateIds": [ids["ours-old"]]},
        {"ProfileId": aws_id("p", 2), "ProfileType": "LOCAL", "As2Id": "EXAMPLE-PHARMACY-GROUP",
         "Name": "ours-new", "CertificateIds": [ids["ours-new"]]},
    ]
    connectors = []
    for number, partner in enumerate(PARTNERS, 1):
        attached = [ids[c[0]] for c in CERTS if c[1] == partner and c[6]]
        profiles.append({"ProfileId": aws_id("p", 10 + number), "ProfileType": "PARTNER",
                         "As2Id": partner.upper(), "Name": partner, "CertificateIds": attached})
        connectors.append({
            "ConnectorId": aws_id("c", number),
            "Url": f"https://as2.{partner}.example/inbox",
            "As2Config": {
                "LocalProfileId": aws_id("p", 1),
                "PartnerProfileId": aws_id("p", 10 + number),
                "SigningAlgorithm": "SHA256",
                "EncryptionAlgorithm": "AES256_CBC",
                "MdnResponse": "SYNC",
            },
            "Tags": [{"Key": "partner", "Value": partner}],
        })

    schedules = []
    for name, report, partner, cron, zone, _ in JOBS:
        file = report.lower().replace(",", "").replace(" ", "-")
        schedules.append({
            "Name": name,
            "Description": report,
            "ScheduleExpression": cron,
            "ScheduleExpressionTimezone": zone,
            "State": "ENABLED",
            "Target": {
                "Arn": "arn:aws:scheduler:::aws-sdk:transfer:startFileTransfer",
                "Input": json.dumps({
                    "ConnectorId": aws_id("c", PARTNERS.index(partner) + 1),
                    "SendFilePaths": [f"/example-reports/{file}.csv"],
                }),
            },
        })

    for name, value in (("schedules", schedules), ("connectors", connectors),
                        ("profiles", profiles), ("certificates", certificates)):
        (DATA / f"{name}.json").write_text(json.dumps(value, indent=1) + "\n")
    rows = ["partner,loads_our_new_certificate_on,certificates_of_ours_it_can_hold"]
    rows += [f"{p},{LOADS[p][0]},{LOADS[p][1]}" for p in PARTNERS]
    (DATA / "partners.csv").write_text("\n".join(rows) + "\n")
    rows = ["job,retry_after_minutes"] + [f"{j[0]},{j[5]}" for j in JOBS if j[5]]
    (DATA / "retries.csv").write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
