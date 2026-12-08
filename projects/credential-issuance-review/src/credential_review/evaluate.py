"""Offline eval. (1) Validator: customers with injected faults and clean controls, per-rule
precision and recall. (2) Diagnosis: does the proposed fix sequence reach a passing flow, and does
it name every injected cause. (3) Requirement tagging over labelled sentences. The fault injectors
and the detectors were written together, so this is a regression guard, not a benchmark."""

from __future__ import annotations

import random
from typing import Any

from . import data, flow, plan

GATE = {"precision": 0.95, "recall": 0.95, "converged": 0.95, "tags": 0.9}

FAULTS: dict[str, dict[str, Any]] = {
    "meta.https": {"knob": "issuer_url", "bad": "http://issuer.example.gov", "for": {"mdoc", "vc"}},
    "offer.tx_code": {"knob": "tx_code", "bad": False, "for": {"mdoc", "vc"}},
    "status.present": {"knob": "status_list_url", "bad": None, "for": {"mdoc", "vc"}},
    "sig.alg": {"knob": "alg", "bad": "HS256", "for": {"mdoc", "vc"}},
    "key.cover": {"knob": "dsc_not_after", "bad": "2026-12-31", "for": {"mdoc", "vc"}},
    "map.parse": {"knob": "date_format", "bad": "%d/%m/%Y", "for": {"mdoc", "vc"}},
    "mdoc.digest": {"knob": "digest_alg", "bad": "SHA-1", "for": {"mdoc"}},
    "mdoc.doctype": {"knob": "doctype", "bad": "org.iso.18013.5.1.mDl", "for": {"mdoc"}},
    "mdoc.mso_validity": {"knob": "validity_days", "bad": 900, "for": {"mdoc"}},
    "vc.pii": {"knob": "include_ssn", "bad": True, "for": {"vc"}, "only": "workforce-agency"},
}
BASES = [("motor-vehicles", {}), ("licensing-board", {}),
         ("workforce-agency", {"issuer_url": "https://benefits-issuer.example.gov",
                               "status_list_url": "https://benefits-issuer.example.gov/status/1",
                               "tx_code": True, "include_ssn": False, "date_format": "%m/%d/%Y",
                               "dsc_not_after": "2032-06-30", "validity_days": 365})]

TAGGED = [
    ("Issue a mobile driving licence that follows ISO 18013-5.", {"format"}),
    ("Revoke a credential within an hour of a suspension.", {"status"}),
    ("The signing key must stay in a hardware security module, we use an HSM.", {"keys"}),
    ("Records come from a nightly mainframe export.", {"legacy"}),
    ("Holders prove they are over 21 without showing their birth date.", {"privacy"}),
    ("Wallets receive an OpenID4VCI offer.", {"issuance"}),
    ("Employers verify a licence offline.", {"verification"}),
    ("Do not disclose the home address.", {"privacy"}),
    ("Signing certificates come from the state PKI.", {"keys"}),
    ("Read licence data from the PostgreSQL registry.", {"legacy"}),
    ("Offline verification must work for employers.", {"verification"}),
    ("A revoked licence must show as revoked within a day.", {"status"}),
    ("Phone wallets from several vendors must accept the offer.", {"issuance"}),
    ("Issue the licence as a W3C verifiable credential.", {"format"}),
    ("The team lunch is on Friday.", set()),
    ("Claimants never share their number, only status.", {"privacy"}),
    ("Batch export runs at night.", {"legacy"}),
    ("Eligibility ends: the credential must be revoked the same day.", {"status"}),
    ("Rotate the KMS key every year.", {"keys"}),
    ("Wallet partners test weekly.", {"issuance"}),
]

DEFERRABLE_FREE = {"meta.https", "offer.tx_code", "map.parse"}


def _scores(tp: int, fp: int, fn: int) -> dict[str, Any]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3)}


def _trial(rng: random.Random) -> tuple[str, dict[str, Any], set[str]]:
    cid, base = rng.choice(BASES)
    fmt = data.CUSTOMERS[cid]["format"]
    pool = [k for k, f in FAULTS.items() if fmt in f["for"] and f.get("only", cid) == cid]
    injected = set(rng.sample(pool, rng.choice([0, 0, 1, 1, 2, 3])))
    patches = dict(base)
    for k in injected:
        patches[FAULTS[k]["knob"]] = FAULTS[k]["bad"]
    return cid, patches, injected


def run(seed: int = 7, trials: int = 150) -> dict[str, Any]:
    rng = random.Random(seed)  # noqa: S311
    counts = {k: [0, 0, 0] for k in FAULTS}
    converged = named = clean = 0
    total_faulty = 0
    for _ in range(trials):
        cid, patches, injected = _trial(rng)
        r = flow.run(cid, patches)
        found = {v["rule"] for v in r["violations"]} & set(FAULTS)
        expected = injected & DEFERRABLE_FREE if r["deferred"] else injected
        for k in FAULTS:
            c = counts[k]
            if k in expected and k in found:
                c[0] += 1
            elif k in found:
                c[1] += 1
            elif k in expected:
                c[2] += 1
        if not injected:
            clean += 1
            continue
        total_faulty += 1
        converged += flow.converge(cid, patches)["ready"]
        knobs = {x["knob"] for x in r["causes"]}
        named += {FAULTS[k]["knob"] for k in expected} <= knobs
    per = {k: _scores(*v) for k, v in counts.items()}
    tag_ok = 0
    for text, want in TAGGED:
        got = {t for r in plan.tag_requirements([text]) for t in r["tags"]}
        tag_ok += got == want
    conv = converged / total_faulty if total_faulty else 1.0
    nm = named / total_faulty if total_faulty else 1.0
    tags = tag_ok / len(TAGGED)
    passed = (all(v["precision"] >= GATE["precision"] and v["recall"] >= GATE["recall"]
                  for v in per.values())
              and conv >= GATE["converged"] and nm >= GATE["recall"] and tags >= GATE["tags"])
    return {
        "trials": trials, "clean_controls": clean, "faulty": total_faulty, "per_rule": per,
        "converged": round(conv, 3), "causes_named": round(nm, 3),
        "tagging": {"cases": len(TAGGED), "correct": tag_ok, "accuracy": round(tags, 3)},
        "gate": GATE, "passed": passed,
        "note": "Injectors and detectors were written together: a regression guard, not a benchmark.",
    }


def main() -> None:
    r = run()
    for k, v in r["per_rule"].items():
        print(f"{k:20s} P={v['precision']:.3f} R={v['recall']:.3f} (tp {v['tp']} fp {v['fp']} fn {v['fn']})")
    print(f"converged {r['converged']}  causes named {r['causes_named']}  tagging {r['tagging']}")
    print("PASSED" if r["passed"] else "FAILED")
    raise SystemExit(0 if r["passed"] else 1)


if __name__ == "__main__":
    main()
