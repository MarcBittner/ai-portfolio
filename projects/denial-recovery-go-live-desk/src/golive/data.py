"""Invented provider groups and claim files. No real practice, payer or patient appears here."""

ADS = {"you": "You (Head of Deployment)", "priya": "Priya", "marcus": "Marcus", "lena": "Lena"}

PAYERS = ["Northern Mutual", "Civic Health Plan", "Beacon Benefit"]


def _account(key, name, specialty, owner, day, target, recovered, live_day=None, strategic=False,
             sponsor=True, measure=True, match=100.0, ops=True, trained=True, requests=()):
    return {"key": key, "name": name, "specialty": specialty, "owner": owner, "day": day, "target": target,
            "recovered": recovered, "live_day": live_day, "strategic": strategic, "sponsor": sponsor,
            "measure": measure, "match": match, "ops_staffed": ops, "trained": trained,
            "requests": [dict(zip(("id", "text", "who", "received"), r, strict=True)) for r in requests]}


def accounts() -> list[dict]:
    return [
        _account("northgate", "Northgate Orthopedics", "Orthopedics, 14 providers", "you", 33, 180000, 0,
                 strategic=True, match=0.0, trained=False,
                 requests=[("ng-835", "835 remittance files, last 12 months", "Client IT", True),
                           ("ng-pm", "Claims export from the practice management system", "Client IT", True),
                           ("ng-train", "Training session with the billing team", "Us", False)]),
        _account("lakeshore", "Lakeshore Anesthesia Partners", "Anesthesiology, 40 providers", "you", 140, 240000,
                 96000, live_day=39, strategic=True),
        _account("cedar", "Cedar Hollow Dental Group", "Dental, 6 locations", "priya", 47, 75000, 0, match=99.1,
                 ops=False, requests=[("cd-portal", "Payer portal logins", "Client RCM", False)]),
        _account("prairie", "Prairie Behavioral Health", "Behavioral health, 22 clinicians", "priya", 118, 60000,
                 71000, live_day=31),
        _account("harbor", "Harbor Point Physicians", "Primary care, 9 providers", "lena", 96, 90000, 88000,
                 live_day=55),
        _account("summit", "Summit Ridge Clinic", "Multispecialty, 18 providers", "lena", 12, 110000, 0,
                 measure=False, match=0.0, trained=False, ops=False,
                 requests=[("sr-835", "835 remittance files, last 12 months", "Client IT", False),
                           ("sr-pm", "Claims export from the practice management system", "Client IT", False)]),
        _account("orchard", "Orchard Spine and Pain", "Pain management, 7 providers", "marcus", 78, 85000, 29000,
                 live_day=40),
        _account("bayview", "Bayview Dental Partners", "Dental, 11 locations", "marcus", 69, 70000, 11000,
                 live_day=38),
    ]


def _claims():
    for i in range(50):
        number = 10400 + i
        billed = 420.0 + (i * 137) % 2300
        code = [("CO", "197"), ("CO", "16"), ("PR", "96"), ("CO", "29")][i % 4]
        yield i, number, billed, code


def remit_835() -> str:
    lines = ["ST*835*0001~", "BPR*I*0*C*NON~", "N1*PR*Northern Mutual~", "N1*PE*Northgate Orthopedics~"]
    for _, number, billed, (group, reason) in _claims():
        lines.append(f"CLP*{number}*4*{billed:.2f}*0*0*12*ICN{number}~")
        lines.append(f"CAS*{group}*{reason}*{billed:.2f}~")
    lines.append("SE*105*0001~")
    return "\n".join(lines)


# Claim positions the first export left out, so the client has to be asked for them.
MISSING = (17, 41)


def pm_export(complete: bool = False) -> str:
    rows = ["claim_id,billed,payer,date_of_service"]
    for i, number, billed, _ in _claims():
        if i in MISSING and not complete:
            continue
        claim_id = f"00{number}" if i % 3 == 1 else f"NG-{number}" if i % 5 == 3 else str(number)
        rows.append(f"{claim_id},{billed:.2f},{PAYERS[i % 3]},2026-{(i % 9) + 1:02d}-{(i % 27) + 1:02d}")
    return "\n".join(rows)
