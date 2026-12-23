"""Reads the parts of an X12 835 remittance and a practice-management CSV export that claim matching needs."""

import csv
import io


def parse_835(text: str) -> list[dict]:
    claims: list[dict] = []
    for raw in text.split("~"):
        part = raw.strip().split("*")
        if part[0] == "CLP" and len(part) > 4:
            claims.append({"claim_id": part[1], "status": part[2], "billed": float(part[3]),
                           "paid": float(part[4]), "reasons": []})
        elif part[0] == "CAS" and claims and len(part) > 3:
            claims[-1]["reasons"].append({"code": f"{part[1]}-{part[2]}", "amount": float(part[3])})
    return claims


def parse_pm_export(text: str) -> list[dict]:
    return [{"claim_id": r["claim_id"].strip(), "billed": float(r["billed"]), "payer": r["payer"].strip()}
            for r in csv.DictReader(io.StringIO(text))]


def normalise(claim_id: str, strip_zeros: bool, drop_prefix: bool) -> str:
    out = claim_id.strip()
    if drop_prefix and "-" in out:
        out = out.split("-", 1)[1]
    if strip_zeros:
        out = out.lstrip("0")
    return out


def match(remit: list[dict], export: list[dict], strip_zeros: bool = False, drop_prefix: bool = False) -> dict:
    index = {normalise(r["claim_id"], strip_zeros, drop_prefix): r for r in export}
    matched, unmatched, amount_differs = 0, [], 0
    for claim in remit:
        row = index.get(normalise(claim["claim_id"], strip_zeros, drop_prefix))
        if row is None:
            unmatched.append({"claim_id": claim["claim_id"], "billed": claim["billed"],
                              "reasons": [r["code"] for r in claim["reasons"]]})
            continue
        matched += 1
        amount_differs += abs(row["billed"] - claim["billed"]) > 0.005
    total = len(remit)
    return {"total": total, "matched": matched, "rate": round(100 * matched / total, 1) if total else 0.0,
            "unmatched": unmatched, "amount_differs": amount_differs,
            "denied_amount": round(sum(r["amount"] for c in remit for r in c["reasons"]), 2)}
