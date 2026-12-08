"""Offline regression guard. Cases are hand-labelled: expected findings were worked out on paper from the
option table, not produced by the checker. The search is compared with a seeded random sample."""

from __future__ import annotations

import random
from typing import Any

from . import data, intake, rules

MV = {"format": "mdoc", "presentation": "proximity", "revocation": "none", "verifier_logging": "none",
      "wallet": "state_app", "legacy": "batch_export", "proofing": "ial1", "hosting": "commercial",
      "keys": "hsm"}
BA = {"format": "sd_jwt_vc", "presentation": "online", "revocation": "status_list",
      "verifier_logging": "none", "wallet": "third_party", "legacy": "batch_export", "proofing": "ial2",
      "hosting": "gov_cloud", "keys": "software"}
LB = {"format": "both", "presentation": "proximity", "revocation": "status_list",
      "verifier_logging": "none", "wallet": "third_party", "legacy": "batch_export", "proofing": "ial1",
      "hosting": "gov_cloud", "keys": "hsm"}

# (customer, base, change, findings worked out by hand)
CASES: list[tuple[str, dict, dict, set[str]]] = [
    ("motor-vehicles", MV, {}, {"schedule"}),
    ("motor-vehicles", MV, {"verifier_logging": "full"}, {"privacy", "budget", "schedule"}),
    ("motor-vehicles", MV, {"revocation": "short_lived"}, {"privacy", "budget", "schedule"}),
    ("motor-vehicles", MV, {"presentation": "online"}, {"offline", "budget", "schedule"}),
    ("motor-vehicles", MV, {"wallet": "third_party"}, {"access"}),
    ("motor-vehicles", MV, {"keys": "cloud_kms"}, {"hsm"}),
    ("motor-vehicles", MV, {"format": "sd_jwt_vc"}, {"interop_mdl"}),
    ("motor-vehicles", MV, {"legacy": "replace"}, {"keep_legacy", "budget", "schedule"}),
    ("benefits-agency", BA, {}, {"budget"}),
    ("benefits-agency", BA, {"proofing": "ial1"}, {"ial2"}),
    ("benefits-agency", BA, {"hosting": "commercial"}, {"govcloud"}),
    ("benefits-agency", BA, {"presentation": "proximity"}, {"online", "budget"}),
    ("benefits-agency", BA, {"revocation": "none"}, {"revoke", "budget"}),
    ("benefits-agency", BA, {"format": "mdoc"}, {"interop_vc", "budget"}),
    ("licensing-board", LB, {}, set()),
    ("licensing-board", LB, {"keys": "software"}, {"hsm"}),
    ("licensing-board", LB, {"format": "mdoc"}, {"interop_vc"}),
    ("licensing-board", LB, {"presentation": "online"}, {"offline", "budget"}),
]

SENTENCES: list[tuple[str, str]] = [
    ("The department shall keep no record of which businesses scan a resident's credential.", "privacy"),
    ("Officers in rural counties must be able to verify a credential with no signal.", "offline"),
    ("Residents must be able to present the credential on the online portal from home.", "online"),
    ("The wallet shall work with a screen reader and meet WCAG 2.1 AA.", "access"),
    ("Applicants are identity proofed to NIST 800-63 IAL2 before a credential is issued.", "ial2"),
    ("Resident data must stay in a FedRAMP government cloud region.", "govcloud"),
    ("Issuer signing keys shall be protected by a FIPS 140-3 hardware module.", "hsm"),
    ("A stolen or suspended credential must be invalidated within one business day.", "revoke"),
    ("The existing mainframe records system cannot be replaced in this biennium.", "keep_legacy"),
    ("The mobile driving licence must follow ISO 18013-5 so airports can read it.", "interop_mdl"),
    ("Reciprocity with neighbouring states requires licences employers can check on the web.", "interop_vc"),
    ("No tracking of residents when they use the credential.", "privacy"),
    ("Inspectors work offline in remote areas.", "offline"),
    ("The agency's COBOL batch system stays as the record of truth.", "keep_legacy"),
    ("The wallet must support users with disabilities.", "access"),
    ("The vendor shall provide quarterly reports.", ""),
    ("Training must be offered in two languages.", ""),
]


def run() -> dict[str, Any]:
    case_rows, correct = [], 0
    for cid, base, change, expect in CASES:
        got = set(rules.evaluate(cid, {**base, **change})["failed"])
        ok = got == expect
        correct += ok
        case_rows.append({"customer": cid, "change": change, "expected": sorted(expect),
                          "got": sorted(got), "ok": ok})
    rnd = random.Random(7)
    keys = list(data.OPTIONS)
    search_ok = 0
    sample = 400
    for cid in data.CUSTOMERS:
        rec = rules.recommend(cid)
        best = rules._score(cid, rec["decisions"], None)[0]
        search_ok += all(
            rules._score(cid, {k: rnd.choice(list(data.OPTIONS[k])) for k in keys}, None)[0] >= best
            for _ in range(sample))
    tagged, hits = len(SENTENCES), 0
    for text, want in SENTENCES:
        got = intake.classify(text)
        hits += (got[:1] == [want]) if want else (got == [])
    return {
        "cases": len(CASES), "cases_correct": correct, "case_rows": case_rows,
        "search_customers": len(data.CUSTOMERS), "search_ok": search_ok, "search_sample": sample,
        "sentences": tagged, "sentences_correct": hits,
        "passed": correct == len(CASES) and search_ok == len(data.CUSTOMERS) and hits == tagged,
        "note": "Regression guard: the labelled cases were worked out by hand from the option table, "
                "but the sentences were written by the same author as the keyword rules.",
    }


if __name__ == "__main__":
    r = run()
    print({k: v for k, v in r.items() if k != "case_rows"})
    for row in r["case_rows"]:
        if not row["ok"]:
            print("MISS", row)
