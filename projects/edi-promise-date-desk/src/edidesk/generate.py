"""Made-up claim files with planted faults, and the right answer for each.

The answer is written by the code that plants the fault, never by the code that looks for it.
"""

import json
import random
import sys
from pathlib import Path

PEOPLE = ["Harper", "Quill", "Marlow", "Tansy", "Bexley", "Corwin", "Linden", "Sorrel", "Wren", "Ashby"]
FIRST = ["Nola", "Ezra", "Ivy", "Rufus", "Maren", "Otto", "Cleo", "Jude", "Vera", "Silas"]
PLANS = ["Northbank Health Plan", "Lakemont Mutual", "Redfield Care", "Summit Cross Plan"]

FAULTS = [
    "T1-COUNT", "T1-CONTROL", "T1-NUMBER", "T1-DATE", "T1-CUTOFF",
    "T2-NPI-MISSING", "T2-NPI-DIGIT", "T2-DIAGNOSIS", "T2-MEMBER",
    "T3-TOTAL", "T4-PATIENT", "T4-POINTER",
    "INS-MEMBER-PREFIX", "INS-ACCOUNT-LENGTH", "INS-TEST-FLAG", "INS-APPROVAL",
]
# Faults a check of form alone cannot see: they need amounts or the insurer's own table.
CONTENT_FAULTS = {"T3-TOTAL", "INS-MEMBER-PREFIX", "INS-ACCOUNT-LENGTH", "INS-TEST-FLAG", "INS-APPROVAL"}
UNUSUAL = ["separators", "line-breaks", "zero-charge", "child-patient", "two-batches", "long-number"]


def npi(rng):
    """A provider number that starts with 9, so that it can belong to nobody."""
    digits = "9" + "".join(str(rng.randrange(10)) for _ in range(8))
    total = 24
    for index, char in enumerate(digits):
        value = int(char) * (2 if index % 2 == 0 else 1)
        total += value - 9 if value > 9 else value
    return digits + str((10 - total % 10) % 10)


def money(cents):
    whole, part = divmod(cents, 100)
    return str(whole) if part == 0 else f"{whole}.{part:02d}".rstrip("0")


def rules_for(rng, fault=None):
    """The insurer's own table for one file."""
    rules = [
        {"kind": "INS-MEMBER-PREFIX", "value": rng.choice(["NB", "LM", "RC", "SC"])},
        {"kind": "INS-ACCOUNT-LENGTH", "value": 20},
        {"kind": "INS-TEST-FLAG", "value": "T"},
        {"kind": "INS-APPROVAL", "value": 500000},
    ]
    rng.shuffle(rules)
    return rules


def make_claims(rng, count, prefix):
    claims = []
    for number in range(count):
        claims.append({
            "account": f"AC{rng.randrange(10000, 99999)}{number:03d}",
            "last": rng.choice(PEOPLE),
            "first": rng.choice(FIRST),
            "member": f"{prefix}{rng.randrange(10**8, 10**9)}",
            "born": f"{rng.randrange(1945, 2004)}{rng.randrange(1, 13):02d}{rng.randrange(1, 28):02d}",
            "service": f"202612{rng.randrange(1, 28):02d}",
            "lines": [rng.randrange(20, 900) * 100 + rng.choice([0, 0, 25, 50]) for _ in range(rng.randrange(1, 4))],
            "diagnoses": ["J069", "R051"][: rng.randrange(1, 3)],
            "child": False,
        })
    return claims


def build(spec):
    """Turn a description of a file into its text."""
    e, c, s = spec["element"], spec["component"], spec["segment"]
    kind = spec["kind"]
    version = "005010X222A1" if kind == "professional" else "005010X223A2"
    flag = spec.get("usage", "T")
    isa = ["ISA", "00", " " * 10, "00", " " * 10, "ZZ", "SENDERMADEUP".ljust(15), "ZZ", "DESKMADEUP".ljust(15),
           "270104", "0800", "^", "00501", "000000101", "0", flag, c]
    out = [e.join(isa), e.join(["GS", "HC", "SENDERMADEUP", "DESKMADEUP", "20270104", "0800", "101", "X", version])]
    batches = spec.get("batches") or [spec["claims"]]
    for batch_number, claims in enumerate(batches, start=1):
        control = f"{batch_number:04d}"
        body = [
            ["ST", "837", control, version],
            ["BHT", "0019", "00", f"REF{batch_number}", "20270104", "0800", "CH"],
            ["NM1", "41", "2", spec["client"].upper(), "", "", "", "", "46", "SENDERMADEUP"],
            ["PER", "IC", "EDI DESK", "TE", "5555550100"],
            ["NM1", "40", "2", spec["insurer"].upper(), "", "", "", "", "46", "DESKMADEUP"],
            ["HL", "1", "", "20", "1"],
            ["NM1", "85", "2", spec["client"].upper(), "", "", "", "", "XX", spec["npi"]],
            ["N3", "1 SAMPLE ROAD"],
            ["N4", "SAMPLEVILLE", "OH", "440000000"],
            ["REF", "EI", "990000000"],
        ]
        level = 1
        for claim in claims:
            level += 1
            subscriber = level
            child = claim["child"]
            body.append(["HL", str(subscriber), "1", "22", "1" if child else "0"])
            body.append(["SBR", "P", "" if child or claim.get("not_self") else "18", "", "", "", "", "", "", "CI"])
            body.append(["NM1", "IL", "1", claim["last"].upper(), claim["first"].upper(), "", "", "", "MI", claim["member"]])
            body.append(["N3", "2 SAMPLE STREET"])
            body.append(["N4", "SAMPLEVILLE", "OH", "44000"])
            body.append(["DMG", "D8", claim["born"], "F"])
            body.append(["NM1", "PR", "2", spec["insurer"].upper(), "", "", "", "", "PI", "MADEUP01"])
            if child:
                level += 1
                body.append(["HL", str(level), str(subscriber), "23", "0"])
                body.append(["PAT", "19"])
                body.append(["NM1", "QC", "1", claim["last"].upper(), "PIP"])
                body.append(["N3", "2 SAMPLE STREET"])
                body.append(["N4", "SAMPLEVILLE", "OH", "44000"])
                body.append(["DMG", "D8", "20180412", "M"])
            total = claim.get("total", sum(claim["lines"]))
            place = ["11", "B", "1"] if kind == "professional" else ["11", "A", "1"]
            body.append(["CLM", claim["account"], claim.get("total_text", money(total)), "", "", c.join(place), "Y", "A", "Y", "Y"])
            if kind == "institutional":
                body.append(["DTP", "434", "RD8", f"{claim['service']}-{claim['service']}"])
                body.append(["CL1", "1", "7", "01"])
            if claim.get("approval"):
                body.append(["REF", "G1", claim["approval"]])
            if claim["diagnoses"]:
                codes = [c.join(["ABK" if i == 0 else "ABF", code]) for i, code in enumerate(claim["diagnoses"])]
                body.append(["HI", *codes])
            for line_number, charge in enumerate(claim["lines"], start=1):
                body.append(["LX", str(line_number)])
                if kind == "professional":
                    pointer = claim.get("pointer", "1")
                    body.append(["SV1", c.join(["HC", "99213"]), money(charge), "UN", "1", "", "", pointer])
                    body.append(["DTP", "472", "D8", claim["service"]])
                else:
                    body.append(["SV2", "0300", c.join(["HC", "85025"]), money(charge), "UN", "1"])
                    body.append(["DTP", "472", "D8", claim["service"]])
        count = len(body) + 1 + spec.get("count_off", 0)
        body.append(["SE", str(count), spec.get("se_control", control)])
        out.extend(e.join(segment) for segment in body)
    out.append(e.join(["GE", str(len(batches)), "101"]))
    out.append(e.join(["IEA", "1", "000000101"]))
    if spec.get("cut_off"):
        out = out[: len(out) * 2 // 3]
        return (s.join(out))[:-4]
    return s.join(out) + s


def base_spec(rng, claims_count, kind=None, client="Sample Hospital"):
    rules = rules_for(rng)
    prefix = next(r["value"] for r in rules if r["kind"] == "INS-MEMBER-PREFIX")
    return {
        "element": "*", "component": ":", "segment": "~",
        "kind": kind or rng.choice(["professional", "institutional"]),
        "client": client, "insurer": rng.choice(PLANS), "npi": npi(rng),
        "claims": make_claims(rng, claims_count, prefix),
        "rules": rules,
    }


def plant(rng, spec, fault, how_many=1):
    """Put one cause into a file. The same cause may show in several claims."""
    claims = rng.sample(spec["claims"], min(how_many, len(spec["claims"])))
    if fault in ("T4-POINTER",):
        spec["kind"] = "professional"
    for claim in claims:
        if fault == "T1-NUMBER":
            claim["total_text"] = money(sum(claim["lines"])).replace("0", "O") + "O"
        elif fault == "T1-DATE":
            claim["service"] = rng.choice(["20261131", "20261232", "20260230"])
        elif fault == "T2-DIAGNOSIS":
            claim["diagnoses"] = []
        elif fault == "T2-MEMBER":
            claim["member"] = ""
        elif fault == "T3-TOTAL":
            claim["total"] = sum(claim["lines"]) + rng.choice([-500, 1000, 2500, 1])
        elif fault == "T4-PATIENT":
            claim["child"] = False
            claim["not_self"] = True
        elif fault == "T4-POINTER":
            claim["pointer"] = str(len(claim["diagnoses"]) + 1)
        elif fault == "INS-MEMBER-PREFIX":
            claim["member"] = "ZZ" + claim["member"][2:]
        elif fault == "INS-ACCOUNT-LENGTH":
            claim["account"] = (claim["account"] + "0" * 30)[:24]
        elif fault == "INS-APPROVAL":
            claim["lines"] = [600000]
    if fault == "T1-COUNT":
        spec["count_off"] = rng.choice([-2, -1, 1, 3])
    elif fault == "T1-CONTROL":
        spec["se_control"] = "0009"
    elif fault == "T1-CUTOFF":
        spec["cut_off"] = True
    elif fault == "T2-NPI-MISSING":
        spec["npi"] = ""
    elif fault == "T2-NPI-DIGIT":
        spec["npi"] = spec["npi"][:-1] + str((int(spec["npi"][-1]) + 3) % 10)
    elif fault == "INS-TEST-FLAG":
        spec["usage"] = "P"


def make_unusual(rng, spec, how):
    if how == "separators":
        spec["element"], spec["component"], spec["segment"] = rng.choice([("|", ">", "~"), ("^", "<", "!"), ("|", "\\", "\n")])
        if spec["element"] == "^":
            spec["element"] = "}"
    elif how == "line-breaks":
        spec["segment"] = "~\r\n" if rng.random() < 0.5 else "~\n"
    elif how == "zero-charge":
        spec["claims"][0]["lines"] = spec["claims"][0]["lines"] + [0]
    elif how == "child-patient":
        spec["claims"][0]["child"] = True
    elif how == "two-batches":
        half = len(spec["claims"]) // 2
        spec["batches"] = [spec["claims"][:half], spec["claims"][half:]]
    elif how == "long-number":
        spec["rules"] = [r for r in spec["rules"] if r["kind"] != "INS-ACCOUNT-LENGTH"]
        spec["claims"][0]["account"] = ("LONG" + "7" * 40)[:38]


def count_set(seed):
    """80 files: 56 with one planted cause, 24 clean but unusual."""
    rng = random.Random(seed)
    files, answers = {}, {}
    plan = [(FAULTS[i % len(FAULTS)], None) for i in range(56)] + [(None, UNUSUAL[i % len(UNUSUAL)]) for i in range(24)]
    rng.shuffle(plan)
    for number, (fault, how) in enumerate(plan, start=1):
        spec = base_spec(rng, rng.randrange(2, 7))
        if fault:
            plant(rng, spec, fault, rng.randrange(1, 4))
        else:
            make_unusual(rng, spec, how)
        name = f"file{number:02d}"
        files[name] = {"text": build(spec), "rules": spec["rules"]}
        answers[name] = {"fault": fault, "unusual": how}
    return files, answers


# The seven promises on the page. key, client, insurer, kind, promised, hours on the ticket, developer,
# value of claims waiting per working day in cents, sender's reply time in working days, claims, fault, claims hit.
TICKETS = [
    ("cedar", "Cedar Point Hospital", "Lakemont Mutual", "institutional", "2027-01-06", 15, "Ana", 1800000, 4, 12, None, 0),
    ("alder", "Alder Creek Hospital", "Northbank Health Plan", "institutional", "2027-01-07", 6, "Ana", 4200000, 3, 40,
     "T3-TOTAL", 14),
    ("granite", "Granite Falls Health", "Summit Cross Plan", "professional", "2027-01-15", 8, "Ana", 900000, 3, 9, None, 0),
    ("birch", "Birch Valley Medical Center", "Redfield Care", "institutional", "2027-01-08", 27, "Ben", 6500000, 2, 22,
     "INS-MEMBER-PREFIX", 18),
    ("dogwood", "Dogwood Regional Clinic", "Summit Cross Plan", "professional", "2027-01-13", 4, "Chi", 700000, 4, 8,
     "T4-POINTER", 3),
    ("elm", "Elm Harbor Clinic", "Lakemont Mutual", "professional", "2027-01-05", 5, "Dee", 1100000, 2, 6, "INS-TEST-FLAG", 0),
    ("fir", "Fir Ridge Hospital", "Northbank Health Plan", "institutional", "2027-01-08", 4, "Dee", 600000, 9, 20,
     "T1-CUTOFF", 0),
]


def tickets(seed=104):
    rng = random.Random(seed)
    rows, files = [], {}
    for key, client, insurer, kind, promised, hours, owner, value, reply, claims, fault, hit in TICKETS:
        spec = base_spec(rng, claims, kind, client)
        spec["insurer"] = insurer
        if fault:
            plant(rng, spec, fault, hit or 1)
        files[f"{key}.edi"] = build(spec)
        rows.append({"key": key, "client": client, "insurer": insurer, "kind": kind, "promised": promised, "hours": hours,
                     "owner": owner, "centsPerDay": value, "replyDays": reply, "file": f"{key}.edi", "rules": spec["rules"]})
    return rows, files


def write_tickets(target):
    rows, files = tickets()
    (target / "files").mkdir(parents=True, exist_ok=True)
    (target / "tickets.json").write_text(json.dumps(rows, indent=1) + "\n")
    for name, text in files.items():
        (target / "files" / name).write_bytes(text.encode("ascii"))


if __name__ == "__main__" and sys.argv[1] == "tickets":
    write_tickets(Path(sys.argv[2]))
elif __name__ == "__main__":
    seed, target = int(sys.argv[1]), Path(sys.argv[2])
    files, answers = count_set(seed)
    target.mkdir(parents=True, exist_ok=True)
    (target / "files.json").write_text(json.dumps(files))
    (target / "answers.json").write_text(json.dumps(answers, indent=1) + "\n")
