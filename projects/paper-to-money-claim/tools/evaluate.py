"""Scores the whole path (drawing, reading, recorded model answer, check, rules) on made-up folders.

python tools/evaluate.py            uses the recorded answers
python tools/evaluate.py --record   asks the model again for every folder
"""

import json
import random
import sys
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from claimtrace.check import verify
from claimtrace.extract import parse_answer
from claimtrace.pages import read_pdf
from claimtrace.rules import FIELDS, LABELS, TYPES, cents, decide
from tools.papers import DOCS, build_case

RECORDED = ROOT / "eval" / "recorded"
RESULTS = ROOT / "src/claimtrace/data/evaluation.json"
# Claude Sonnet list price in dollars per million tokens, read from the pricing page on the day named.
PRICE = {"input": 2.0, "output": 10.0, "opened": "2027-01-01",
         "url": "https://platform.claude.com/docs/en/about-claude/pricing"}
SMUDGE_LINES = {"move-out-letter": "Keys returned",
                "deduction-list": "Date this list", "delivery-record": "Delivered and signed",
                "deposit-receipt": "Security deposit"}
SHOPS = ["OAKVIEW TIRES", "BLUE DOOR CAFE", "SUMMIT OUTFITTERS", "GREENLEAF GARDEN", "LAKESIDE BOOKS"]
NAMES = ["Alex", "Blair", "Devon", "Emery", "Finley", "Harper", "Quinn", "Reese", "Sage", "Taylor"]


def made_up_cases(seed: int = 20270101) -> list[dict]:
    rng = random.Random(seed)
    cases = []
    for n in range(24):
        tenant = f"{rng.choice(NAMES)} Sample"
        if n % 3 == 2:
            sent = date(2026, 1, 1) + timedelta(days=rng.randrange(40, 300))
            charge = rng.randrange(900, 48000)
            case = {"kind": "card", "tenant": tenant, "issuer": "Sample Bank Card Services",
                    "merchant": rng.choice(SHOPS), "charge": charge, "bought": sent - timedelta(days=12),
                    "statement_sent": sent, "notice_received": sent + timedelta(days=rng.choice([18, 45, 60, 61, 80])),
                    }
            case["letter_date"] = case["notice_received"] - timedelta(days=rng.randrange(3, 9))
        else:
            keys = date(2026, 1, 5) + timedelta(days=rng.randrange(0, 300))
            paid = rng.randrange(900, 3200) * 100
            spent = rng.choice([9500, 12500, 12501, 26000, 48050, 90000])
            case = {"kind": "deposit", "tenant": tenant, "landlord": "Example Rentals",
                    "unit": f"{rng.randrange(2, 90)} Test Street", "forward": f"{rng.randrange(2, 90)} Trial Road",
                    "deposit_paid": paid, "keys_returned": keys,
                    "list_sent": keys + timedelta(days=rng.choice([9, 16, 21, 22, 30, 41])),
                    "cleaning_repairs": spent, "deductions": [("Cleaning and repairs", spent)],
                    "refunded": paid - spent, "receipts_attached": rng.choice(["yes", "no"]),
                    "lease_gap": rng.choice([-6, 4, 12, 20])}
        case["id"] = f"eval-{n + 1:02d}"
        slugs = [slug for slug, _, _ in DOCS[case["kind"]]]
        case["scanned"] = [s for s in slugs if rng.random() < 0.65]
        case["tilt"] = rng.choice([0, 1.0, 2.5])
        case["noise"] = rng.choice([4, 8, 14])
        if n % 2 == 0:
            marked = [s for s in slugs if s in SMUDGE_LINES]
            if marked:
                slug = rng.choice(marked)
                case["smudge"], case["smudge_line"] = slug, SMUDGE_LINES[slug]
                case["scanned"] = sorted(set(case["scanned"]) | {slug})
        cases.append(case)
    return cases


def truth(case: dict) -> dict:
    def text(name: str) -> str:
        if name in ("charge_first", "charge_second"):
            name = "charge"
        value = case[name] if name != "same_purchase" else "yes"
        if TYPES.get(name) == "money" or name == "charge":
            return f"{value // 100}.{value % 100:02d}"
        return value.isoformat() if isinstance(value, date) else value

    return {name: text(name) for name in FIELDS[case["kind"]]}


def same(name: str, a: str, b: str) -> bool:
    return cents(a) == cents(b) if TYPES[name] == "money" else a == b


def main(record: bool) -> None:
    RECORDED.mkdir(parents=True, exist_ok=True)
    score = {name: {"right": 0, "wrong": 0, "person": 0} for name in LABELS}
    claims = {"right": 0, "wrong": 0, "person": 0}
    counts = {"cases": 0, "documents": 0, "scanned": 0, "smudged": 0, "tilted": 0}
    tokens_in = tokens_out = caught = 0
    model_seconds = read_seconds = 0.0
    misses = []
    for seed, case in enumerate(made_up_cases()):
        papers = build_case(case, seed + 100)
        counts["cases"] += 1
        counts["documents"] += len(papers)
        counts["scanned"] += len(case["scanned"])
        counts["smudged"] += "smudge" in case
        counts["tilted"] += len(case["scanned"]) if case["tilt"] else 0
        start = time.monotonic()
        pages = [page for _, _, data in papers for page in read_pdf(data)]
        read_seconds += time.monotonic() - start
        path = RECORDED / f"{case['id']}.json"
        if record or not path.exists():
            from tools.record import ask

            path.write_text(json.dumps(ask(case["kind"], pages), indent=1) + "\n")
        recorded = json.loads(path.read_text())
        tokens_in += recorded["input_tokens"]
        tokens_out += recorded["output_tokens"]
        model_seconds += recorded["seconds"]
        answer = parse_answer(recorded["answer"])
        facts = verify(case["kind"], answer, pages)
        real = truth(case)
        said = {i.get("field"): i.get("value") for i in answer.get("facts", [])}
        for name, fact in facts.items():
            if fact.value is None:
                score[name]["person"] += 1
                if said.get(name) is not None and not same(name, str(said[name]), real[name]):
                    caught += 1
            elif same(name, fact.value, real[name]):
                score[name]["right"] += 1
            else:
                score[name]["wrong"] += 1
                misses.append(f"{case['id']} {name}: read {fact.value}, paper says {real[name]}")
        got = decide(case["kind"], {k: f.value for k, f in facts.items()})
        want = decide(case["kind"], real)
        if got.needs:
            claims["person"] += 1
        elif (got.status, got.amount, got.disputed) == (want.status, want.amount, want.disputed):
            claims["right"] += 1
        else:
            claims["wrong"] += 1
            misses.append(f"{case['id']} claim: {got.status} {got.amount}, should be {want.status} {want.amount}")
    n = counts["cases"]
    result = {
        "made_on": date.today().isoformat(), **counts,
        "fields": [{"field": k, "label": LABELS[k], **v} for k, v in score.items() if sum(v.values())],
        "totals": {k: sum(v[k] for v in score.values()) for k in ("wrong", "right", "person")},
        "caught": caught,
        "claims": claims,
        "tokens_in_per_case": round(tokens_in / n), "tokens_out_per_case": round(tokens_out / n),
        "cost_per_case_usd": round((tokens_in * PRICE["input"] + tokens_out * PRICE["output"]) / n / 1e6, 4),
        "model_seconds_per_case": round(model_seconds / n, 1),
        "reading_seconds_per_case": round(read_seconds / n, 1),
        "price": PRICE,
    }
    RESULTS.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "fields"}))
    for field in result["fields"]:
        print(field["field"], field["wrong"], field["right"], field["person"])
    print("\n".join(misses))


if __name__ == "__main__":
    main("--record" in sys.argv)
