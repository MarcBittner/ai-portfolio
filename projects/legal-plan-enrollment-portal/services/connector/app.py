#!/usr/bin/env python3
"""Connector microservice: adapters for the external systems the legal plan talks to.

Runs as its own process and HTTP port so the Django API integrates over the
network rather than importing another system's code. All data is synthetic.

  GET  /health
  GET  /v1/systems
  POST /v1/eligibility/verify      employer HR feed: employment status and plan code
  GET  /v1/providers/slots         attorney network: open consultation slots
  POST /v1/providers/hold          attorney network: hold a slot (honours X-Retry-Attempt and simulate_fault)
  POST /v1/documents/packet        document vault: create the matter's document packet
  POST /v1/billing/ledger          billing ledger: gross fee, plan share and member share
  POST /v1/notifications/send      notification gateway: queue a member notice
  POST /v1/payroll/deduction       payroll: set the member's monthly premium deduction (honours X-Retry-Attempt and simulate_fault)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SERVICE = "legal-plan-connector"
SYSTEMS = [
    {"system": "employer-hr-feed", "role": "employment status and plan code per employee"},
    {"system": "provider-network", "role": "network attorneys and open consultation slots"},
    {"system": "document-vault", "role": "document packets for each matter"},
    {"system": "billing-ledger", "role": "fee entries split between plan and member"},
    {"system": "notification-gateway", "role": "member notices"},
    {"system": "payroll", "role": "monthly premium deductions for enrollment elections"},
]

EMPLOYEES = {
    "M-1001": {"status": "active", "plan_code": "GOLD", "employer_group": "Northwind Logistics", "state": "IL"},
    "M-1002": {"status": "active", "plan_code": "GOLD", "employer_group": "Northwind Logistics", "state": "TX"},
    "M-1003": {"status": "active", "plan_code": "SILVER", "employer_group": "Riverside Health", "state": "NY"},
    "M-1004": {"status": "active", "plan_code": "BRONZE", "employer_group": "Harbor & Pine Retail", "state": "OH"},
    "M-1005": {"status": "terminated", "plan_code": "BRONZE", "employer_group": "Harbor & Pine Retail", "state": "OH"},
}

ATTORNEYS = {
    "will_estate": [
        {"attorney_id": "AT-201", "name": "Ruth Calloway", "firm": "Calloway Elder Law", "state": "IL", "slot": (1, "10:00 CT")},
        {"attorney_id": "AT-202", "name": "Hector Marin", "firm": "Marin Estate Counsel", "state": "TX", "slot": (1, "13:30 CT")},
        {"attorney_id": "AT-203", "name": "Ada Okafor", "firm": "Okafor & Reyes LLP", "state": "NY", "slot": (2, "09:15 ET")},
        {"attorney_id": "AT-204", "name": "Peter Lindqvist", "firm": "Lakefront Legal Group", "state": "OH", "slot": (2, "11:00 ET")},
    ],
    "contract_review": [
        {"attorney_id": "AT-210", "name": "Simone Duarte", "firm": "Duarte Commercial Law", "state": "IL", "slot": (1, "11:45 CT")},
        {"attorney_id": "AT-211", "name": "Grant Petty", "firm": "Petty & Holt", "state": "TX", "slot": (2, "14:00 CT")},
        {"attorney_id": "AT-212", "name": "Mina Shah", "firm": "Shah Contract Partners", "state": "NY", "slot": (1, "16:00 ET")},
        {"attorney_id": "AT-213", "name": "Elliot Bauer", "firm": "Bauer Legal", "state": "OH", "slot": (3, "10:30 ET")},
    ],
    "family_consult": [
        {"attorney_id": "AT-220", "name": "Nora Whitlock", "firm": "Whitlock Family Law", "state": "IL", "slot": (2, "10:00 CT")},
        {"attorney_id": "AT-221", "name": "Ivan Petrov", "firm": "Petrov & Associates", "state": "TX", "slot": (1, "15:00 CT")},
        {"attorney_id": "AT-222", "name": "Clara Nguyen", "firm": "Nguyen Family Counsel", "state": "NY", "slot": (3, "09:00 ET")},
        {"attorney_id": "AT-223", "name": "Jonas Reiner", "firm": "Reiner Legal Group", "state": "OH", "slot": (2, "13:00 ET")},
    ],
    "identity_theft": [
        {"attorney_id": "AT-230", "name": "Marta Nowak", "firm": "Nowak Identity Defense", "state": "IL", "slot": (1, "09:00 CT")},
        {"attorney_id": "AT-231", "name": "Devon Pike", "firm": "Pike Legal", "state": "TX", "slot": (2, "11:30 CT")},
        {"attorney_id": "AT-232", "name": "Lila Farrow", "firm": "Farrow & Stone", "state": "NY", "slot": (1, "14:15 ET")},
        {"attorney_id": "AT-233", "name": "Caleb Ortiz", "firm": "Ortiz Legal Services", "state": "OH", "slot": (3, "12:00 ET")},
    ],
}

FEES = {
    "will_estate": Decimal("450.00"),
    "contract_review": Decimal("250.00"),
    "family_consult": Decimal("300.00"),
    "identity_theft": Decimal("200.00"),
}

PACKET_DOCS = {
    "will_estate": ["Intake questionnaire", "Draft will", "Durable power of attorney", "Healthcare directive"],
    "contract_review": ["Intake questionnaire", "Contract copy", "Review summary sheet"],
    "family_consult": ["Intake questionnaire", "Consultation agenda"],
    "identity_theft": ["Intake questionnaire", "Identity theft affidavit", "Creditor letter template"],
}


def ref(prefix: str, value: str) -> str:
    return prefix + "-" + hashlib.sha1(value.encode()).hexdigest()[:8].upper()


def slot_label(business_days: int, clock: str) -> str:
    day = date.today()
    while business_days:
        day += timedelta(days=1)
        business_days -= day.weekday() < 5
    return f"{day:%a} {day.day} {day:%b}, {clock}"


def dated(attorney: dict) -> dict:
    return {**attorney, "slot": slot_label(*attorney["slot"])}


def cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def handle(method: str, path: str, query: dict, body: dict, headers: dict) -> tuple[int, dict]:
    retry_attempt = str(headers.get("x-retry-attempt", "0"))
    if method == "GET" and path == "/health":
        return 200, {"status": "ok", "service": SERVICE, "systems": [s["system"] for s in SYSTEMS]}
    if method == "GET" and path == "/v1/systems":
        return 200, {"service": SERVICE, "systems": SYSTEMS}
    if method == "POST" and path == "/v1/eligibility/verify":
        employee_id = str(body.get("employee_id", ""))
        record = EMPLOYEES.get(employee_id)
        if not record:
            return 404, {"error": "unknown employee", "system": "employer-hr-feed"}
        return 200, {"employee_id": employee_id, **record, "source_system": "employer-hr-feed"}
    if method == "GET" and path == "/v1/providers/slots":
        matter_type = query.get("matter_type", "")
        state = query.get("state", "")
        rows = [dated(a) for a in ATTORNEYS.get(matter_type, []) if not state or a["state"] == state]
        return 200, {"matter_type": matter_type, "state": state, "slots": rows, "source_system": "provider-network"}
    if method == "POST" and path == "/v1/providers/hold":
        matter_id = str(body.get("matter_id", ""))
        matter_type = str(body.get("matter_type", ""))
        state = str(body.get("state", ""))
        fault = str(body.get("simulate_fault", "none"))
        if fault == "outage" or (fault == "transient" and retry_attempt == "0"):
            detail = "provider directory timed out" if fault == "outage" else "provider directory slow response"
            return 503, {"error": detail, "retryable": fault != "outage", "system": "provider-network", "attempt": retry_attempt}
        rows = [a for a in ATTORNEYS.get(matter_type, []) if not state or a["state"] == state] or ATTORNEYS.get(matter_type, [])
        if not rows:
            return 404, {"error": "no attorney in network for matter type", "system": "provider-network"}
        chosen = rows[int(hashlib.sha1(matter_id.encode()).hexdigest(), 16) % len(rows)]
        return 200, {
            "booking_ref": ref("BK", matter_id),
            "attorney": chosen["name"],
            "firm": chosen["firm"],
            "slot": dated(chosen)["slot"],
            "attempt": retry_attempt,
            "source_system": "provider-network",
        }
    if method == "POST" and path == "/v1/documents/packet":
        matter_id = str(body.get("matter_id", ""))
        matter_type = str(body.get("matter_type", ""))
        docs = PACKET_DOCS.get(matter_type, ["Intake questionnaire"])
        return 200, {"packet_id": ref("PK", matter_id), "documents": docs, "source_system": "document-vault"}
    if method == "POST" and path == "/v1/billing/ledger":
        matter_id = str(body.get("matter_id", ""))
        matter_type = str(body.get("matter_type", ""))
        try:
            coverage = int(body.get("coverage_percent", 0))
        except (TypeError, ValueError):
            return 400, {"error": "coverage_percent must be an integer", "system": "billing-ledger"}
        gross = FEES.get(matter_type)
        if gross is None:
            return 400, {"error": "unknown matter type", "system": "billing-ledger"}
        plan_pays = cents(gross * Decimal(coverage) / Decimal(100))
        member_due = cents(gross - plan_pays)
        return 200, {
            "entry_id": ref("BL", matter_id),
            "gross": f"{cents(gross)}",
            "plan_pays": f"{plan_pays}",
            "member_due": f"{member_due}",
            "currency": "USD",
            "source_system": "billing-ledger",
        }
    if method == "POST" and path == "/v1/payroll/deduction":
        employee_id = str(body.get("employee_id", ""))
        plan_code = str(body.get("plan_code", ""))
        fault = str(body.get("simulate_fault", "none"))
        if fault == "outage" or (fault == "transient" and retry_attempt == "0"):
            return 503, {"error": "payroll batch window is busy", "system": "payroll", "retryable": True}
        if employee_id not in EMPLOYEES:
            return 404, {"error": "unknown employee", "system": "payroll"}
        try:
            premium = cents(Decimal(str(body.get("monthly_premium", ""))))
        except Exception:
            return 400, {"error": "monthly_premium must be a decimal amount", "system": "payroll"}
        return 200, {
            "entry_id": ref("PR", f"{employee_id}-{plan_code}"),
            "monthly_premium": f"{premium}",
            "first_deduction": "next pay period",
            "source_system": "payroll",
        }
    if method == "POST" and path == "/v1/notifications/send":
        matter_id = str(body.get("matter_id", ""))
        return 200, {
            "notification_id": ref("NT", matter_id),
            "channel": "email",
            "status": "queued",
            "source_system": "notification-gateway",
        }
    return 404, {"error": f"no route {method} {path}"}


class Handler(BaseHTTPRequestHandler):
    server_version = "legal-plan-connector"

    def _dispatch(self, method: str) -> None:
        length = int(self.headers.get("content-length", "0") or "0")
        raw = self.rfile.read(length) if length else b""
        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send(400, {"error": "invalid JSON"})
            return
        if not isinstance(body, dict):
            self._send(400, {"error": "JSON object required"})
            return
        query: dict[str, str] = {}
        if "?" in self.path:
            query = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
            path = urlsplit(self.path).path
        else:
            path = self.path
        headers = {k.lower(): v for k, v in self.headers.items()}
        try:
            code, payload = handle(method, path, query, body, headers)
        except Exception as exc:  # keep one bad request from taking the adapter down
            code, payload = 500, {"error": f"connector error: {exc}"}
        if code != 200:
            payload.setdefault("attempt", str(headers.get("x-retry-attempt", "0")))
        self._send(code, payload)

    def _send(self, code: int, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.send_header("x-service", SERVICE)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("connector " + (fmt % args) + "\n")


def create_server(host: str = "127.0.0.1", port: int = 8090) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="legal-plan connector microservice")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args(argv)
    server = create_server(args.host, args.port)
    print(f"connector listening on {args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
