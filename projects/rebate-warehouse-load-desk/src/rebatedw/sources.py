"""Invented change events from three business apps, delivered in four batches."""

SYSTEMS = {"account": "quoting and billing", "contract": "contracts", "invoice_line": "billing"}

# The quoting app and the billing app name the same customer differently; the tax id is shared.
_CUSTOMERS = [
    ("11-1001", "Q-17", "Northwind Fixtures", "B-900", "NORTHWIND FIXTURES LLC"),
    ("22-2002", "Q-24", "Bluebird Dental Supply", "B-911", "Bluebird Dental Sply."),
    ("33-3003", "Q-31", "Kestrel Foods", "B-925", "KESTREL FOODS INC"),
    ("44-4004", "Q-46", "Granite Pump Works", "B-938", "Granite Pumpworks"),
]


def _event(batch, seq, system, entity, key, op, **payload):
    return {"batch": batch, "seq": seq, "system": system, "entity": entity, "key": key, "op": op, "payload": payload}


def _contract(batch, seq, key, tax_id, rate, start, op="I"):
    return _event(batch, seq, "contracts", "contract", key, op, tax_id=tax_id, rebate_rate=rate, effective_from=start)


def _line(batch, seq, key, tax_id, contract, date, amount, op="I"):
    return _event(batch, seq, "billing", "invoice_line", key, op, tax_id=tax_id, contract=contract,
                  sale_date=date, amount=amount)


def events() -> list[dict]:
    out = []
    seq = 0

    def nxt():
        nonlocal seq
        seq += 10
        return seq

    for tax_id, q_id, q_name, b_id, b_name in _CUSTOMERS:
        out.append(_event(1, nxt(), "quoting", "account", q_id, "I", tax_id=tax_id, name=q_name))
        out.append(_event(1, nxt(), "billing", "account", b_id, "I", tax_id=tax_id, name=b_name))
    out.append(_contract(1, nxt(), "CT-71", "11-1001", 0.03, "2026-01-01"))
    out.append(_contract(1, nxt(), "CT-72", "22-2002", 0.02, "2026-01-01"))
    out.append(_contract(1, nxt(), "CT-73", "33-3003", 0.04, "2026-01-01"))
    for key, tax_id, ct, date, amount in [
        ("INV-1001/1", "11-1001", "CT-71", "2026-02-03", 12000), ("INV-1001/2", "11-1001", "CT-71", "2026-02-18", 8000),
        ("INV-1002/1", "22-2002", "CT-72", "2026-02-07", 5400), ("INV-1002/2", "22-2002", "CT-72", "2026-03-02", 6100),
        ("INV-1003/1", "33-3003", "CT-73", "2026-02-11", 22000), ("INV-1003/2", "33-3003", "CT-73", "2026-03-09", 18000),
    ]:
        out.append(_line(1, nxt(), key, tax_id, ct, date, amount))

    # Batch 2: amendment, correction, cancellation and a redelivery.
    out.append(_contract(2, nxt(), "CT-71", "11-1001", 0.05, "2026-04-01", op="U"))
    older = _line(2, nxt(), "INV-1002/2", "22-2002", "CT-72", "2026-03-02", 5900, op="U")
    out.append(_line(2, nxt(), "INV-1002/2", "22-2002", "CT-72", "2026-03-02", 5600, op="U"))
    out.append(older)  # an earlier correction, delivered after the later one
    out.append(_line(2, nxt(), "INV-1003/1", "33-3003", "CT-73", "2026-02-11", 22000, op="D"))
    out.append(_line(2, nxt(), "INV-1004/1", "11-1001", "CT-71", "2026-04-06", 15000))
    out.append(dict(next(e for e in out if e["key"] == "INV-1001/1"), batch=2))

    # Batch 3: a sale from before the amendment arrives late; another arrives before its contract.
    out.append(_line(3, nxt(), "INV-1005/1", "11-1001", "CT-71", "2026-03-27", 9000))
    out.append(_line(3, nxt(), "INV-1006/1", "44-4004", "CT-74", "2026-04-12", 31000))
    out.append(_line(3, nxt(), "INV-1007/1", "33-3003", "CT-73", "2026-04-15", 14000))

    # Batch 4: the missing contract arrives.
    out.append(_contract(4, nxt(), "CT-74", "44-4004", 0.025, "2026-04-01"))
    out.append(_line(4, nxt(), "INV-1008/1", "22-2002", "CT-72", "2026-04-20", 7200))
    return out


BATCHES = {
    1: "First full extract from all three apps",
    2: "Rate amendment, corrections out of order, a cancellation, a repeat",
    3: "A late invoice and an invoice whose contract has not arrived",
    4: "The missing contract arrives",
}


def control_total(batch: int) -> float:
    """What the billing app itself would report: the newest version of each invoice line not cancelled."""
    newest: dict[str, dict] = {}
    for e in events():
        if (e["entity"] == "invoice_line" and e["batch"] <= batch
                and (e["key"] not in newest or e["seq"] > newest[e["key"]]["seq"])):
            newest[e["key"]] = e
    return float(sum(e["payload"]["amount"] for e in newest.values() if e["op"] != "D"))
