"""Labelled questions and claims, written by hand, including ones the checks are expected to find hard."""
import time

from .check import judge
from .search import MODES, Index

QUESTIONS = [
    ("How much notice must a landlord give to end a monthly tenancy in Kenya?", "KE Tenancy Amendment 2026 s.3"),
    ("Can a landlord in Kenya lock a tenant out without a court order?", "KE Tenancy Act 2019 s.13"),
    ("What is the largest rental deposit allowed in Kenya?", "KE Tenancy Act 2019 s.18"),
    ("What notice ends a monthly paid job in Kenya?", "KE Employment Act 2018 s.35"),
    ("Does a Kenyan employer have to hear a worker before firing for misconduct?", "KE Employment Act 2018 s.41"),
    ("Cap on compensation for unfair termination in Kenya", "KE Employment Act 2018 s.49"),
    ("Is a hearing after the dismissal letter was signed valid in Kenya?", "[2026] KE-ELRC 402 [12]"),
    ("Deadline to notify the Commissioner of a data breach in Kenya", "KE Data Protection Regulations 2021 s.38"),
    ("How fast must a data breach be reported in Zambia?", "ZM Data Protection Act 2021 s.49"),
    ("Redundancy pay per year of service in Zambia", "ZM Employment Code 2019 s.55"),
    ("Who must prove the reason for termination was valid in Zambia?", "[2023] ZM-HC 77 [9]"),
    ("Can a Zambian contract shorten the statutory notice period?", "[2023] ZM-HC 77 [14]"),
    ("Penalty for filing an annual return late in Malawi", "MW Companies Amendment 2026 s.2"),
    ("How often can a Malawi landlord raise the rent?", "MW Rent Act 2016 s.22"),
    ("May a Malawian landlord evict a tenant who is in arrears?", "[2022] MW-HC 31 [15]"),
    ("Time limit to sue on a simple contract in Nigeria", "NG Limitation Law 2015 s.8"),
    ("Can a Nigerian lending app message a borrower's contacts?", "NG Lending Notice 2022/4 s.6"),
    ("What does a digital lender pay to renew in Nigeria?", "NG Lending Notice 2026/11 s.4"),
]

# (claim with citation, supported?, kind of fault)
CLAIMS = [
    ("A landlord in Kenya must give at least 60 days written notice to end a monthly tenancy. {KE Tenancy Amendment 2026 s.3}", True, ""),
    ("A landlord must not lock the premises without a court order. {KE Tenancy Act 2019 s.13}", True, ""),
    ("The deposit must not exceed 2 months rent. {KE Tenancy Act 2019 s.18}", True, ""),
    ("A dismissal without a hearing is unfair even if there was a valid reason. {[2024] KE-ELRC 14 [18]}", True, ""),
    ("Breaches must be notified to the Commissioner within 72 hours. {KE Data Protection Regulations 2021 s.38}", True, ""),
    ("Redundancy pay is two months basic pay for each completed year of service. {ZM Employment Code 2019 s.55}", True, ""),
    ("Late filing of the annual return carries a penalty of 200,000 kwacha. {MW Companies Amendment 2026 s.2}", True, ""),
    ("A simple contract claim must not be brought after six years. {NG Limitation Law 2015 s.8}", True, ""),
    ("Lenders are forbidden to read a borrower's contacts. {NG Lending Notice 2022/4 s.6}", True, ""),
    ("The landlord needs to give one month of notice in writing. {MW Rent Act 2016 s.20}", True, ""),
    ("A landlord may end a monthly tenancy on 30 days notice. {KE Tenancy Act 2019 s.12}", False, "repealed law"),
    ("The late filing penalty is 50,000 kwacha. {MW Companies Act 2013 s.176}", False, "repealed law"),
    ("In Zambia a breach must be reported within 72 hours. {KE Data Protection Regulations 2021 s.38}", False, "wrong jurisdiction"),
    ("In Malawi a monthly job ends on 30 days written notice. {ZM Employment Code 2019 s.53}", False, "wrong jurisdiction"),
    ("Compensation for unfair dismissal is capped at 24 months wages. {KE Employment Act 2018 s.49}", False, "wrong figure"),
    ("Zambian controllers have 48 hours to report a breach. {ZM Data Protection Act 2021 s.49}", False, "wrong figure"),
    ("The court awarded twelve months gross wages. {[2026] KE-ELRC 402 [19]}", False, "wrong figure"),
    ("The Supreme Court held that oral notice is enough. {[2021] KE-SC 5 [3]}", False, "invented source"),
    ("A tenant may withhold rent until repairs are done. {KE Tenancy Act 2019 s.44}", False, "invented source"),
    ("Arrears of rent give a landlord the right to evict without a court order. {[2022] MW-HC 31 [15]}", False, "reversed meaning"),
    ("A digital lender may access a borrower's contact list. {NG Lending Notice 2022/4 s.6}", False, "reversed meaning"),
    ("An employer may hear the employee before dismissing for misconduct. {KE Employment Act 2018 s.41}", False, "reversed meaning"),
    ("The employee bears the burden of proving the reason for termination was invalid. {[2023] ZM-HC 77 [9]}", False, "reversed meaning"),
    ("A tenant is entitled to keep the premises after paying a surrender premium. {MW Rent Act 2016 s.20}", False, "unsupported"),
    ("Directors are personally fined and disqualified for persistent default. {MW Companies Act 2013 s.175}", False, "unsupported"),
    ("Unfair termination also carries reinstatement and punitive damages. {[2024] KE-ELRC 14 [27]}", False, "unsupported"),
    ("Every dismissal in Kenya needs approval from a labour officer.", False, "no source"),
]

GATE = {"recall": 0.9, "caught": 0.85, "false_alarms": 0.15}


def retrieval(index: Index) -> list[dict]:
    out = []
    for mode, label in MODES.items():
        found, rr, stale, started = 0, 0.0, 0, time.perf_counter()
        for q, gold in QUESTIONS:
            ids = [h["id"] for h in index.search(q, mode)]
            stale += any(index.passages[i].repealed_by for i in ids)
            if gold in ids:
                found += 1
                rr += 1 / (ids.index(gold) + 1)
        n = len(QUESTIONS)
        out.append({"mode": mode, "label": label, "recall": found / n, "mrr": rr / n, "stale": stale,
                    "ms": (time.perf_counter() - started) * 1000 / n})
    return out


def citations(index: Index) -> dict:
    kinds: dict[str, list[int]] = {}
    wrong, caught, bad, alarms, good = [], 0, 0, 0, 0
    for claim, supported, kind in CLAIMS:
        v = judge(claim, index.passages)
        if supported:
            good += 1
            alarms += not v["ok"]
        else:
            bad += 1
            caught += not v["ok"]
            row = kinds.setdefault(kind, [0, 0])
            row[0] += not v["ok"]
            row[1] += 1
        if v["ok"] != supported:
            wrong.append({"claim": v["sentence"], "expected": "supported" if supported else kind,
                          "got": "passed" if v["ok"] else v["problem"]})
    return {"caught": caught, "bad": bad, "false_alarms": alarms, "good": good,
            "kinds": [{"kind": k, "caught": c, "total": t} for k, (c, t) in kinds.items()], "wrong": wrong}


def report(index: Index) -> dict:
    r, c = retrieval(index), citations(index)
    best = r[-1]
    gate = [
        {"rule": f"Right passage in the top 3 for at least {GATE['recall']:.0%} of questions",
         "value": f"{best['recall']:.0%}", "pass": best["recall"] >= GATE["recall"]},
        {"rule": f"At least {GATE['caught']:.0%} of bad citations caught",
         "value": f"{c['caught']} of {c['bad']}", "pass": c["caught"] / c["bad"] >= GATE["caught"]},
        {"rule": f"No more than {GATE['false_alarms']:.0%} of good citations flagged",
         "value": f"{c['false_alarms']} of {c['good']}", "pass": c["false_alarms"] / c["good"] <= GATE["false_alarms"]},
        {"rule": "No repealed law returned", "value": f"{best['stale']} questions", "pass": best["stale"] == 0},
    ]
    return {"retrieval": r, "citations": c, "gate": gate, "release": all(g["pass"] for g in gate),
            "questions": len(QUESTIONS), "claims": len(CLAIMS)}
