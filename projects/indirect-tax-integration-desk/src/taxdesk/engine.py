"""Indirect tax determination. All jurisdictions, rates and documents are invented or illustrative."""

from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Rule:
    jurisdiction: str
    product: str
    tax_type: str
    rate: Decimal
    effective: str
    reverse_charge: bool = False


@dataclass(frozen=True)
class Certificate:
    customer: str
    jurisdiction: str
    number: str
    expires: str


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def find_rule(rules, jurisdiction: str, product: str, date: str):
    hits = [r for r in rules if r.jurisdiction == jurisdiction and r.product == product and r.effective <= date]
    return max(hits, key=lambda r: r.effective, default=None)


def determine(doc: dict, rules, certificates) -> dict:
    """Return the tax due on one document and the steps that led to it. An error means the document must not post."""
    steps = [f"Source: {doc['source']} document {doc['id']} dated {doc['date']}, net {doc['net']} {doc['currency']}"]
    steps.append(f"Jurisdiction: {doc['jurisdiction']} (from the ship-to address)")
    rule = find_rule(rules, doc["jurisdiction"], doc["product"], doc["date"])
    if rule is None:
        steps.append(f"Taxability: no rule for {doc['product']} in {doc['jurisdiction']}")
        return {"tax": None, "tax_type": None, "error": "no_rule", "steps": steps}
    steps.append(f"Taxability: {doc['product']} is {rule.tax_type} taxable, rule effective {rule.effective}")
    cert = max(
        (c for c in certificates if c.customer == doc["customer"] and c.jurisdiction == doc["jurisdiction"]),
        key=lambda c: c.expires,
        default=None,
    )
    if doc.get("claims_exempt"):
        if cert is None or cert.expires < doc["date"]:
            found = f"certificate {cert.number} expired {cert.expires}" if cert else "no certificate on file"
            steps.append(f"Exemption: claimed, but {found}")
            return {"tax": None, "tax_type": rule.tax_type, "error": "certificate", "steps": steps}
        steps.append(f"Exemption: certificate {cert.number} valid to {cert.expires}")
        return {"tax": Decimal("0.00"), "tax_type": rule.tax_type, "error": None, "steps": steps}
    if rule.reverse_charge and doc.get("buyer_tax_id"):
        steps.append(f"Reverse charge: business buyer {doc['buyer_tax_id']} accounts for the VAT, seller charges 0.00")
        return {"tax": Decimal("0.00"), "tax_type": rule.tax_type, "error": None, "steps": steps}
    tax = money(Decimal(doc["net"]) * rule.rate / 100)
    steps.append(f"Calculation: {doc['net']} x {rule.rate}% = {tax} {doc['currency']}")
    return {"tax": tax, "tax_type": rule.tax_type, "error": None, "steps": steps}


def rule_dict(rule: Rule) -> dict:
    return {**asdict(rule), "rate": str(rule.rate)}
