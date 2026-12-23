"""In-memory state of the integration: source documents, tax rules, certificates, ERP ledger and audit log."""

import hashlib
import json
import threading
from datetime import date
from decimal import Decimal, InvalidOperation

from .engine import Certificate, Rule, determine, find_rule, money, rule_dict

TODAY = "2026-12-22"

ISSUES = {
    "no_rule": "No tax rule for this product and place",
    "certificate": "Exemption certificate missing or expired",
    "mismatch": "Billing charged a different tax",
    "unposted": "ERP did not confirm the posting",
}


def _doc(i, source, when, customer, jurisdiction, product, net, billed, currency="USD", **extra):
    return {"id": i, "source": source, "date": when, "customer": customer, "jurisdiction": jurisdiction,
            "product": product, "net": net, "billed_tax": billed, "currency": currency, **extra}


def seed_documents():
    return [
        _doc("INV-1001", "Billing", "2026-12-02", "Northfield Labs", "US-TX", "GPU compute", "48000.00", "3000.00"),
        _doc("INV-1002", "Billing", "2026-12-03", "Lakeside Research Institute", "US-NY", "GPU compute",
             "22000.00", "0.00", claims_exempt=True),
        _doc("INV-1003", "Billing", "2026-12-04", "Brightwater AI GmbH", "DE", "GPU compute", "61000.00", "0.00",
             currency="EUR", buyer_tax_id="DE000000000"),
        _doc("INV-1004", "Billing", "2026-12-07", "Tidewater Robotics", "US-WA", "Object storage",
             "12500.00", "812.50"),
        _doc("INV-1005", "Salesforce order", "2026-12-09", "Hillcrest Studios", "GB", "Support plan",
             "9000.00", "1800.00", currency="GBP"),
        _doc("INV-1006", "Billing", "2026-12-11", "Meridian Bio", "US-IL", "Object storage", "18000.00", "0.00"),
        _doc("PO-2001", "Procurement", "2026-12-14", "Internal use", "US-TX", "Server hardware",
             "210000.00", "13125.00"),
        _doc("INV-1007", "Billing", "2026-12-16", "Northfield Labs", "IN", "GPU compute", "15000.00", "2700.00"),
    ]


def seed_rules():
    def r(j, p, t, rate, effective="2025-01-01", rc=False):
        return Rule(j, p, t, Decimal(rate), effective, rc)

    return [
        r("US-TX", "GPU compute", "sales tax", "6.25"),
        r("US-TX", "Server hardware", "use tax", "6.25"),
        r("US-NY", "GPU compute", "sales tax", "8.875"),
        r("DE", "GPU compute", "VAT", "19", rc=True),
        r("US-WA", "Object storage", "sales tax", "9.2"),
        r("US-WA", "GPU compute", "sales tax", "9.2"),
        r("GB", "Support plan", "VAT", "20"),
        r("IN", "GPU compute", "GST", "18"),
    ]


def seed_certificates():
    return [Certificate("Lakeside Research Institute", "US-NY", "NY-EX-4471", "2026-11-30")]


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.documents = {d["id"]: d for d in seed_documents()}
            self.rules = seed_rules()
            self.certificates = seed_certificates()
            self.ledger = {}
            self.changes = []
            self.audit = []
            self.timeouts = {"INV-1005"}
            self.failed = set()
            self.log("system", "Loaded sample documents, rules and certificates")

    def log(self, actor, action):
        previous = self.audit[-1]["hash"] if self.audit else ""
        entry = {"seq": len(self.audit) + 1, "actor": actor, "action": action}
        entry["hash"] = hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()[:12]
        self.audit.append(entry)

    def document(self, doc_id):
        if doc_id not in self.documents:
            raise Problem(404, f"Unknown document {doc_id}")
        return self.documents[doc_id]

    def view(self, doc):
        result = determine(doc, self.rules, self.certificates)
        tax = result["tax"]
        issue = result["error"]
        posted = self.ledger.get(doc["id"])
        if not issue and not posted:
            if tax != Decimal(doc["billed_tax"]):
                issue = "mismatch"
            elif doc["id"] in self.failed:
                issue = "unposted"
        status = "posted" if posted else "blocked" if issue else "ready"
        return {**doc, "tax": None if tax is None else str(tax), "tax_type": result["tax_type"],
                "status": status, "issue": None if posted else issue,
                "issue_text": None if posted else ISSUES.get(issue), "steps": result["steps"], "ledger": posted}

    def post(self, doc_id, actor="integration"):
        """Post once to the ERP ledger. The key makes a retry after a lost reply safe."""
        with self.lock:
            doc = self.document(doc_id)
            view = self.view(doc)
            if view["ledger"]:
                return {**view["ledger"], "replayed": True}
            if view["status"] == "blocked" and view["issue"] != "unposted":
                raise Problem(409, view["issue_text"])
            if doc_id in self.timeouts:
                self.timeouts.discard(doc_id)
                self.failed.add(doc_id)
                self.log(actor, f"ERP timed out posting {doc_id}; nothing recorded")
                raise Problem(504, "The ERP timed out. It is safe to retry.")
            entry = {"key": f"tax:{doc_id}", "tax": view["tax"], "tax_type": view["tax_type"],
                     "currency": doc["currency"], "account": "2200 Tax payable"}
            self.ledger[doc_id] = entry
            self.failed.discard(doc_id)
            self.log(actor, f"Posted {doc_id}: {entry['tax']} {entry['currency']} {entry['tax_type']}")
            return {**entry, "replayed": False}

    def reissue(self, doc_id, actor):
        with self.lock:
            doc = self.document(doc_id)
            view = self.view(doc)
            if view["issue"] != "mismatch":
                raise Problem(409, "Only a document with a tax difference can be re-issued")
            self.log(actor, f"Re-issued {doc_id} in billing: tax {doc['billed_tax']} -> {view['tax']}")
            doc["billed_tax"] = view["tax"]

    def add_certificate(self, doc_id, number, expires, actor):
        with self.lock:
            doc = self.document(doc_id)
            try:
                date.fromisoformat(expires)
            except ValueError:
                raise Problem(422, "Expiry must be a date, YYYY-MM-DD") from None
            if not number.strip():
                raise Problem(422, "Certificate number is required")
            if expires < doc["date"]:
                raise Problem(422, f"Certificate expires before the document date {doc['date']}")
            self.certificates.append(Certificate(doc["customer"], doc["jurisdiction"], number.strip(), expires))
            self.log(actor, f"Added certificate {number.strip()} for {doc['customer']}, valid to {expires}")

    def propose(self, jurisdiction, product, tax_type, rate, effective, author):
        with self.lock:
            try:
                value = Decimal(rate)
                date.fromisoformat(effective)
            except (InvalidOperation, ValueError):
                raise Problem(422, "Rate must be a number and the effective date YYYY-MM-DD") from None
            if not value.is_finite() or not 0 <= value <= 50:
                raise Problem(422, "Rate must be between 0 and 50")
            if not (jurisdiction.strip() and product.strip() and author.strip()):
                raise Problem(422, "Jurisdiction, product and your name are required")
            current = find_rule(self.rules, jurisdiction, product, effective)
            rule = Rule(jurisdiction, product, tax_type, value, effective, bool(current and current.reverse_charge))
            change = {"id": len(self.changes) + 1, "rule": rule, "author": author.strip(), "approver": None}
            self.changes.append(change)
            self.log(change["author"], f"Proposed {jurisdiction} {product} at {value}% from {effective}")
            return self.change_view(change)

    def regression(self, rule):
        """Recalculate every document with and without the proposed rule and report what moves."""
        rows = []
        for doc in self.documents.values():
            before = determine(doc, self.rules, self.certificates)
            after = determine(doc, [*self.rules, rule], self.certificates)
            if (before["tax"], before["error"]) != (after["tax"], after["error"]):
                rows.append({"id": doc["id"], "posted": doc["id"] in self.ledger,
                             "before": ISSUES[before["error"]] if before["error"] else str(money(before["tax"])),
                             "after": ISSUES[after["error"]] if after["error"] else str(money(after["tax"]))})
        return {"tested": len(self.documents), "changed": rows}

    def change_view(self, change):
        view = {"id": change["id"], "rule": rule_dict(change["rule"]), "author": change["author"],
                "approver": change["approver"]}
        view["regression"] = change.get("result") or self.regression(change["rule"])
        return view

    def approve(self, change_id, approver):
        with self.lock:
            change = next((c for c in self.changes if c["id"] == change_id), None)
            if change is None:
                raise Problem(404, "Unknown change")
            if change["approver"]:
                raise Problem(409, "Already published")
            name = approver.strip()
            if not name:
                raise Problem(422, "Approver name is required")
            if name.casefold() == change["author"].casefold():
                self.log(name, f"Refused: tried to approve own change {change_id}")
                raise Problem(403, "Segregation of duties: the author cannot approve their own change")
            change["result"] = self.regression(change["rule"])
            change["approver"] = name
            self.rules.append(change["rule"])
            self.log(name, f"Approved and published change {change_id}")
            return self.change_view(change)

    def state(self):
        with self.lock:
            docs = [self.view(d) for d in self.documents.values()]
            return {
                "today": TODAY,
                "documents": docs,
                "counts": {s: sum(d["status"] == s for d in docs) for s in ("blocked", "ready", "posted")},
                "changes": [self.change_view(c) for c in self.changes],
                "audit": list(reversed(self.audit)),
            }
