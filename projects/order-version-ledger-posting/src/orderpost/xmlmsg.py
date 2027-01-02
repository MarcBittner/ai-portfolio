"""Reading and checking one SyncSalesOrder message."""

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

NS = "http://schema.infor.com/InforOAGIS/2"
MAX_BYTES = 200_000


class Broken(Exception):
    def __init__(self, field, value, text):
        super().__init__(text)
        self.field, self.value, self.text = field, value, text


@dataclass(frozen=True)
class Line:
    number: int
    item_id: str
    unit: str
    ordered: int
    shipped: int
    price_cents: int


@dataclass(frozen=True)
class Order:
    tenant: str | None
    accounting_entity: str
    location: str
    document_id: str
    revision: str
    variation: int
    customer_id: str
    status: str
    currency: str
    bod_id: str
    created: str
    lines: tuple

    def content(self):
        """What the order says, without the envelope: two copies of one version compare equal."""
        rows = sorted((n.number, n.item_id, n.unit, n.ordered, n.shipped, n.price_cents) for n in self.lines)
        return json.dumps([self.customer_id, self.status, self.currency, rows])


def _path(path):
    return "/".join(f"{{{NS}}}{p}" for p in path.split("/"))


def _need(node, path, pattern=r".{1,80}"):
    found = node.find(_path(path))
    text = (found.text or "").strip() if found is not None else ""
    if not re.fullmatch(pattern, text, re.ASCII):
        raise Broken(path.split("/")[-1], text[:80], f"The field {path} is missing or not readable.")
    return text


def _cents(text):
    whole, _, part = text.partition(".")
    return int(whole) * 100 + int(part.ljust(2, "0"))


def parse(body: bytes) -> Order:
    if len(body) > MAX_BYTES:
        raise Broken("file", f"{len(body)} bytes", "The file is over 200 KB.")
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise Broken("file", "encoding", "The file is not UTF-8.") from None
    if "<!DOCTYPE" in text or "\0" in text:
        raise Broken("file", "DOCTYPE", "A file with a DOCTYPE is refused.")
    try:
        root = ET.fromstring(body)
    except (ET.ParseError, LookupError, ValueError):
        raise Broken("file", "XML", "The file is not well-formed XML.") from None
    if root.tag != _path("SyncSalesOrder"):
        raise Broken("root", root.tag[-80:], "This is not a SyncSalesOrder message.")
    order = root.find(_path("DataArea/SalesOrder"))
    area = root.find(_path("ApplicationArea"))
    if order is None or area is None:
        raise Broken("DataArea", "", "The message has no ApplicationArea or no sales order.")
    if not _need(area, "Sender/LogicalID").startswith("lid://"):
        raise Broken("LogicalID", "", "The sender's logical id does not begin with lid://.")
    head = order.find(_path("Header"))
    ident = head.find(_path("DocumentID/ID")) if head is not None else None
    if ident is None:
        raise Broken("DocumentID", "", "The order has no document id.")
    for attribute, pattern in (("variationID", r"\d{1,15}"), ("accountingEntity", r".{1,40}"), ("location", r".{1,40}")):
        if not re.fullmatch(pattern, ident.get(attribute, ""), re.ASCII):
            raise Broken(attribute, ident.get(attribute, "")[:80], f"The document id has no readable {attribute}.")
    lines = []
    for node in order.findall(_path("Line")):
        units = []
        for tag in ("Quantity", "ShippedQuantity"):
            quantity = _need(node, tag, r"\d{1,6}")
            units.append((node.find(_path(tag)).get("unitCode", "")[:10], int(quantity)))
        (unit, ordered), (shipped_unit, shipped) = units
        if not unit or unit != shipped_unit or shipped > ordered:
            raise Broken("ShippedQuantity", f"{shipped} {shipped_unit}", "Shipped and ordered quantity do not fit.")
        lines.append(Line(int(_need(node, "LineNumber", r"\d{1,4}")), _need(node, "Item/ItemID/ID"), unit, ordered,
                          shipped, _cents(_need(node, "UnitPrice/Amount", r"\d{1,7}(\.\d{1,2})?"))))
    if not lines or len({n.number for n in lines}) != len(lines) or len(lines) > 200:
        raise Broken("Line", str(len(lines)), "The order needs lines with different line numbers.")
    if not ident.text or not ident.text.strip():
        raise Broken("ID", "", "The order number is empty.")
    sync_tenant = root.find(_path("DataArea/Sync/TenantID"))
    return Order(
        tenant=sync_tenant.text if sync_tenant is not None else None,
        accounting_entity=ident.get("accountingEntity"),
        location=ident.get("location"),
        document_id=ident.text.strip()[:80],
        revision=_need(head, "DocumentID/RevisionID", r"\d{1,6}"),
        variation=int(ident.get("variationID")),
        customer_id=_need(head, "CustomerParty/PartyIDs/ID"),
        status=_need(head, "Status/Code"),
        currency=_need(head, "CurrencyCode", r"USD"),
        bod_id=_need(area, "BODID", r".{1,300}"),
        created=_need(area, "CreationDateTime"),
        lines=tuple(lines),
    )
