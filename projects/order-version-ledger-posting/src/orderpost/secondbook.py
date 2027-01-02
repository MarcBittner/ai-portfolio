"""The second program: what the ledger should hold, read from the newest version of each order alone.

It shares no code with the rest of the package and imports only the standard library.
"""

import json
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

DATA = Path(__file__).parent / "data"
N = "{http://schema.infor.com/InforOAGIS/2}"


def newest_versions(bodies):
    newest = {}
    for body in bodies:
        order = ET.fromstring(body).find(f"{N}DataArea/{N}SalesOrder")
        ident = order.find(f"{N}Header/{N}DocumentID/{N}ID")
        key = (ident.get("location"), ident.text)
        version = int(ident.get("variationID"))
        if key not in newest or version > newest[key][0]:
            newest[key] = (version, order)
    return newest


def expected(bodies, bottles_per_case=12):
    """{(site, order): (money owed, sales, tax, cost, stock, units)} in cents, debits minus credits."""
    rates = {c["id"]: Decimal(c["tax_bp"]) / 10000 for c in json.loads((DATA / "customers.json").read_text())}
    costs = {i["id"]: i["cost_cents"] for i in json.loads((DATA / "items.json").read_text())}
    book = {}
    for key, (_, order) in newest_versions(bodies).items():
        net = cost = units = Decimal(0)
        for line in order.findall(f"{N}Line"):
            shipped = line.find(f"{N}ShippedQuantity")
            quantity = Decimal(shipped.text)
            net += quantity * Decimal(line.find(f"{N}UnitPrice/{N}Amount").text) * 100
            pieces = quantity * (bottles_per_case if shipped.get("unitCode") == "CS" else 1)
            units += pieces
            cost += pieces * costs[line.find(f"{N}Item/{N}ItemID/{N}ID").text]
        customer = order.find(f"{N}Header/{N}CustomerParty/{N}PartyIDs/{N}ID").text
        tax = (net * rates[customer]).quantize(Decimal(1), ROUND_HALF_UP)
        if units:
            book[key] = tuple(int(x) for x in (net + tax, -net, -tax, cost, -cost, units))
    return book
