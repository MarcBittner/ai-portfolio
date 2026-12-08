"""Mock dealer-systems backend: a REST surface and a SOAP surface over per-tenant data.

Every call is scoped to one tenant; a VIN or deal from another tenant is simply not
found. Writes support dry_run and an undo log so an approval gate and a rollback
path have something real to call.
"""

import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from agent_sandbox.data import TENANTS, fresh

MARGIN_FLOOR = 200
SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
SVC_NS = "urn:dealer:service"
MAX_SOAP_BYTES = 4096


class Sandbox:
    def __init__(self) -> None:
        self.db = fresh()
        self.undo: dict[str, dict] = {}
        self._tx = 0

    def _tenant(self, tenant: str) -> dict | None:
        return self.db.get(tenant) if tenant in TENANTS else None

    def rest(self, tenant: str, method: str, path: str, query: dict | None = None,
             body: dict | None = None) -> tuple[int, dict]:
        data = self._tenant(tenant)
        if data is None:
            return 404, {"error": "unknown tenant"}
        query, body = query or {}, body or {}
        parts = [p for p in path.split("/") if p]
        if method == "GET" and parts == ["vehicles"]:
            days = int(query.get("min_stock_days", 0))
            rows = [v for v in data["vehicles"]
                    if v["stock_days"] >= days and v["status"] == "in_stock"]
            return 200, {"vehicles": sorted(rows, key=lambda v: -v["stock_days"])}
        if method == "GET" and len(parts) == 2 and parts[0] == "vehicles":
            v = next((v for v in data["vehicles"] if v["vin"] == parts[1]), None)
            return (200, v) if v else (404, {"error": "vehicle not found"})
        if method == "GET" and parts == ["deals"]:
            rows = [d for d in data["deals"]
                    if query.get("status") in (None, d["status"])
                    and query.get("id") in (None, d["id"])]
            return 200, {"deals": rows}
        if method == "POST" and len(parts) == 3 and parts[0] == "deals":
            return self._write(data, parts[1], parts[2], body, bool(query.get("dry_run")))
        if method == "POST" and len(parts) == 2 and parts[0] == "undo":
            return self._undo(data, parts[1])
        return 404, {"error": "no such route"}

    def _write(self, data: dict, deal_id: str, action: str, body: dict,
               dry_run: bool) -> tuple[int, dict]:
        deal = next((d for d in data["deals"] if d["id"] == deal_id), None)
        if deal is None:
            return 404, {"error": "deal not found"}
        amount = body.get("amount")
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            return 422, {"error": "amount must be a positive whole number"}
        if action == "price-adjustment":
            cost = next(v["cost"] for v in data["vehicles"] if v["vin"] == deal["vin"])
            after = deal["amount"] - amount
            if after < cost + MARGIN_FLOOR:
                return 422, {"error": "below margin floor",
                             "price_after": after, "floor": cost + MARGIN_FLOOR}
            effect = {"field": "amount", "before": deal["amount"], "after": after}
        elif action == "deposit-refund":
            if amount > deal["deposit_held"]:
                return 422, {"error": "refund exceeds deposit held",
                             "deposit_held": deal["deposit_held"]}
            effect = {"field": "deposit_held", "before": deal["deposit_held"],
                      "after": deal["deposit_held"] - amount}
        else:
            return 404, {"error": "no such action"}
        if dry_run:
            return 200, {"dry_run": True, "deal": deal_id, **effect}
        self._tx += 1
        tx = f"TX-{self._tx:04d}"
        deal[effect["field"]] = effect["after"]
        self.undo[tx] = {"deal": deal_id, **effect, "tenant_data": id(data)}
        return 200, {"tx": tx, "deal": deal_id, **effect}

    def _undo(self, data: dict, tx: str) -> tuple[int, dict]:
        rec = self.undo.get(tx)
        if rec is None or rec["tenant_data"] != id(data):
            return 404, {"error": "transaction not found"}
        deal = next(d for d in data["deals"] if d["id"] == rec["deal"])
        deal[rec["field"]] = rec["before"]
        del self.undo[tx]
        return 200, {"rolled_back": tx, "deal": rec["deal"], "restored": rec["before"]}

    def soap(self, tenant: str, xml: str) -> tuple[int, str]:
        if len(xml.encode()) > MAX_SOAP_BYTES:
            return 413, _fault("Client", "request too large")
        if re.search(r"<!(DOCTYPE|ENTITY)", xml, re.I):
            return 400, _fault("Client", "DTD and entities are not allowed")
        data = self._tenant(tenant)
        if data is None:
            return 404, _fault("Client", "unknown tenant")
        try:
            body = ET.fromstring(xml).find(f"{{{SOAP_NS}}}Body")
            op = body[0] if body is not None and len(body) else None
        except ET.ParseError:
            return 400, _fault("Client", "malformed XML")
        if op is None or op.tag != f"{{{SVC_NS}}}GetRepairOrders":
            return 400, _fault("Client", "unknown operation")
        vin = (op.findtext(f"{{{SVC_NS}}}Vin") or "").strip()
        status = (op.findtext(f"{{{SVC_NS}}}Status") or "").strip()
        rows = [r for r in data["repair_orders"]
                if r["vin"] == vin and status in ("", r["status"])]
        items = "".join(
            f"<RepairOrder><Id>{r['id']}</Id><Status>{r['status']}</Status>"
            f"<Total>{r['total']}</Total><Concern>{escape(r['concern'])}</Concern>"
            f"</RepairOrder>" for r in rows)
        return 200, _envelope(f'<GetRepairOrdersResponse xmlns="{SVC_NS}">{items}'
                              "</GetRepairOrdersResponse>")


def _envelope(inner: str) -> str:
    return (f'<soapenv:Envelope xmlns:soapenv="{SOAP_NS}"><soapenv:Body>{inner}'
            "</soapenv:Body></soapenv:Envelope>")


def _fault(code: str, msg: str) -> str:
    return _envelope(f"<soapenv:Fault><faultcode>{code}</faultcode>"
                     f"<faultstring>{escape(msg)}</faultstring></soapenv:Fault>")


def soap_request(vin: str, status: str = "") -> str:
    st = f"<Status>{escape(status)}</Status>" if status else ""
    return _envelope(f'<GetRepairOrders xmlns="{SVC_NS}"><Vin>{escape(vin)}</Vin>{st}'
                     "</GetRepairOrders>")


def parse_repair_orders(xml: str) -> list[dict]:
    root = ET.fromstring(xml)
    fault = root.find(f".//{{{SOAP_NS}}}Fault")
    if fault is not None:
        raise ValueError(fault.findtext("faultstring") or "SOAP fault")
    out = []
    for ro in root.iter(f"{{{SVC_NS}}}RepairOrder"):
        row = {c.tag.split("}")[-1].lower(): c.text or "" for c in ro}
        row["total"] = int(row["total"])
        out.append(row)
    return out
