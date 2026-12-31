"""A made-up bank: 200 interfaces, the same on every run."""
import random

MT = {"MT103": "pacs.008", "MT202": "pacs.009", "MT940": "camt.053", "MT910": "camt.054"}
STYLES = ["batch file", "sync REST", "SOAP on ESB", "message queue", "event stream", "database link"]
PLATFORMS = ["IBM Integration Bus", "TIBCO", "Mule 3", "Apache Camel", "custom Java", "stored procedure"]
FIELDS = ["id", "source", "target", "style", "message", "platform", "effort_days", "depends_on", "money", "idempotent", "hops", "owner", "contract", "needs_full_data"]

DOMAINS = {
    "payments": (["payment hub", "SWIFT gateway", "RTGS adapter", "sanctions screening", "fraud engine"], ["core banking", "payment hub", "AML monitoring", "treasury"]),
    "accounts": (["core banking", "ledger"], ["statement service", "corporate portal", "data warehouse", "tax office feed"]),
    "onboarding": (["onboarding app", "KYC provider", "national ID service"], ["CRM", "core banking", "document store"]),
    "cards": (["card switch", "ATM network"], ["core banking", "fraud engine", "card scheme"]),
    "government": (["e-government gateway", "customs system"], ["payment hub", "core banking", "central bank reporting"]),
}


def sample() -> list[dict]:
    rng = random.Random(7)
    rows = [
        _row(1, "canonical payment model", "all payment services", "event stream", "JSON", "custom Java", 30, [], full=True),
        _row(2, "MT to MX translator", "SWIFT gateway", "message queue", "XML", "Apache Camel", 25, ["IF-001"], full=True),
        _row(3, "idempotency store", "payment hub", "sync REST", "JSON", "custom Java", 12, ["IF-001"]),
    ]
    mix = ["payments"] * 40 + ["accounts"] * 25 + ["onboarding"] * 14 + ["cards"] * 12 + ["government"] * 9
    for n in range(4, 201):
        domain = rng.choice(mix)
        source, target = (rng.choice(side) for side in DOMAINS[domain])
        while target == source:
            target = rng.choice(DOMAINS[domain][1])
        message = rng.choice(["JSON", "XML", "CSV"])
        if domain == "payments" and rng.random() < 0.62:
            message = rng.choice(["MT103", "MT103", "MT202", "MT910"])
        elif domain == "accounts" and rng.random() < 0.4:
            message = "MT940"
        elif domain == "government" and rng.random() < 0.3:
            message = "MT103"
        elif domain == "cards":
            message = "ISO 8583"
        style = "batch file" if message in ("MT940", "CSV") else rng.choices(STYLES[1:], [3, 3, 3, 2, 1])[0]
        money = domain in ("payments", "cards") and style != "batch file"
        needs = []
        if message in MT:
            needs = ["IF-001", "IF-002"] + (["IF-003"] if money and rng.random() < 0.5 else [])
            earlier = [r["id"] for r in rows[3:] if r["message"] in MT]
            if earlier and rng.random() < 0.15:
                needs.append(rng.choice(earlier))
        rows.append(_row(
            n, source, target, style, message, rng.choice(PLATFORMS[:-1] if style != "database link" else ["stored procedure"]),
            rng.choice([5, 8, 8, 10, 13, 16]), needs, money=money, idem=not money or rng.random() < 0.55,
            hops=rng.choice([1, 1, 2, 3, 4]) if style == "sync REST" else 1,
            owner=rng.random() > 0.08, contract=rng.random() > 0.3,
            full=message in MT and (target in ("AML monitoring", "statement service", "central bank reporting", "data warehouse") or source == "sanctions screening"),
        ))
    return rows


def _row(n, source, target, style, message, platform, effort, needs, money=False, idem=True, hops=1, owner=True, contract=True, full=False) -> dict:
    return dict(zip(FIELDS, [f"IF-{n:03d}", source, target, style, message, platform, effort, needs, money, idem, hops, owner, contract, full], strict=True))
