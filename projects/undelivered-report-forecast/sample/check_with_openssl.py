"""Ask the openssl program about every delivery, at the very second it runs.

For each attempt a small file is signed with our real made-up key and verified against exactly
the certificates this partner holds at that second (openssl cms, -attime). The partner's own
certificate is verified the same way (openssl verify, -attime). Which certificate AWS would pick
at all (attached to the profile, between Active and Inactive Date) is a second reading of AWS's
rules, written here apart from the page's own. Only the list of delivery times is shared.

    python3 sample/check_with_openssl.py
"""

import csv
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reportforecast import engine  # noqa: E402  (for the list of delivery times only)

DATA = ROOT / "src/reportforecast/data"
KEYS = ROOT / "sample/keys"
EASTERN = ZoneInfo("America/New_York")


def read(name):
    return json.loads((DATA / f"{name}.json").read_text())


CERTS = {c["Description"]: c for c in read("certificates")}
NAME_OF = {c["CertificateId"]: name for name, c in CERTS.items()}
ATTACHED = {p["Name"]: [NAME_OF[i] for i in p["CertificateIds"]]
            for p in read("profiles") if p["ProfileType"] == "PARTNER"}
with open(DATA / "partners.csv", newline="") as handle:
    TABLE = {row["partner"]: row for row in csv.DictReader(handle)}


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def loads_at(partner):
    day = TABLE[partner]["loads_our_new_certificate_on"]
    return datetime.fromisoformat(f"{day}T09:00").replace(tzinfo=EASTERN) if day else None


def switched_at(choice, partner):
    today, before = datetime(2027, 3, 8, 17, tzinfo=EASTERN), datetime(2027, 3, 18, 17, tzinfo=EASTERN)
    loads = loads_at(partner)
    if choice == "none":
        return None
    if choice == "tonight":
        return today
    if choice == "thursday" or loads is None:
        return before
    if loads <= datetime(2027, 3, 8, 8, tzinfo=EASTERN):
        return today
    if TABLE[partner]["certificates_of_ours_it_can_hold"] == "1":
        return loads
    return (loads + timedelta(days=1)).replace(hour=9)


def openssl(*args):
    return subprocess.run(["openssl", *args], capture_output=True, timeout=60).returncode == 0


@cache
def pem(folder, *names):
    path = Path(folder) / ("_".join(names) + ".pem")
    path.write_text("".join(CERTS[n]["Certificate"] for n in names))
    return str(path)


def partner_certificate_ok(folder, partner, when):
    for name in ATTACHED[partner]:
        if not stamp(CERTS[name]["ActiveDate"]) <= when <= stamp(CERTS[name]["InactiveDate"]):
            continue  # AWS does not use it then, whatever the certificate itself says
        file = pem(folder, name)
        if openssl("verify", "-no-CApath", "-no-CAstore", "-attime", str(int(when.timestamp())), "-CAfile", file, file):
            return True
    return False


def one_attempt(folder, work, choice, partner, when):
    switch = switched_at(choice, partner)
    ours = "ours-new" if switch and when >= switch else "ours-old"
    message, signed = work / "report.txt", work / "report.p7"
    message.write_text(f"example report for {partner}, {when.isoformat()}\n")
    if not openssl("cms", "-sign", "-binary", "-nodetach", "-in", str(message), "-signer", pem(folder, ours),
                   "-inkey", str(KEYS / f"{ours}.key"), "-outform", "DER", "-out", str(signed)):
        raise RuntimeError(f"could not sign with {ours}; run sample/make_sample.py first")
    loads = loads_at(partner)
    if loads is None:
        stores = [("ours-old",), ("ours-old", "ours-new")]  # we do not know which of the two is true
    elif when < loads:
        stores = [("ours-old",)]
    elif TABLE[partner]["certificates_of_ours_it_can_hold"] == "1":
        stores = [("ours-new",)]
    else:
        stores = [("ours-old", "ours-new")]
    theirs = partner_certificate_ok(folder, partner, when)
    answers = {
        openssl("cms", "-verify", "-binary", "-inform", "DER", "-in", str(signed), "-no-CApath", "-no-CAstore",
                "-CAfile", pem(folder, *store), "-attime", str(int(when.timestamp())), "-out", str(work / "out"))
        and theirs
        for store in stores
    }
    return "unknown" if len(answers) == 2 else "arrives" if answers.pop() else "fails"


def one_delivery(folder, job):
    number, choice, run = job
    work = Path(folder) / str(number)
    work.mkdir()
    states = [one_attempt(folder, work, choice, run.partner, at) for at in run.attempts]
    best = next((s for s in ("arrives", "unknown") if s in states), "fails")
    return choice, f"{run.job}|{run.local}", best


def main():
    runs = [r for r in engine.runs(engine.load()) if r.attempts]
    jobs = [(n, c, r) for n, (c, r) in enumerate((c, r) for c in engine.CHOICES for r in runs)]
    choices = {c: {} for c in engine.CHOICES}
    with tempfile.TemporaryDirectory() as folder:
        for name in CERTS:
            pem(folder, name)
        pem(folder, "ours-old", "ours-new")
        with ThreadPoolExecutor(max_workers=2) as pool:
            for choice, key, state in pool.map(lambda j: one_delivery(folder, j), jobs):
                choices[choice][key] = state
    version = subprocess.run(["openssl", "version"], capture_output=True, text=True, timeout=30).stdout.split(" (")[0]
    out = {"made_with": version.strip(), "command": "python3 sample/check_with_openssl.py", "choices": choices}
    (DATA / "openssl_table.json").write_text(json.dumps(out, indent=0, sort_keys=True) + "\n")
    print(f"{len(jobs)} answers written with {out['made_with']}")


if __name__ == "__main__":
    main()
