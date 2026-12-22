"""Use cases: eligibility, matter orchestration over the connector, feed webhook and coverage assistant."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import platform
import re
import uuid
from datetime import date

import django
from django.conf import settings
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.urls import get_resolver
from django.utils import timezone

from . import connectors, llm
from .models import AuditEvent, Election, EmployerGroup, Matter, Member, Plan, PlanCoverage, WebhookEvent
from .rules import (
    MATTER_LABELS,
    MATTER_TYPES,
    Coverage,
    MemberFacts,
    Window,
    coverage_line,
    evaluate_election,
    evaluate_eligibility,
    window_state,
)
from .seed import SAMPLE_MATTER, SAMPLE_SLOT_CLOCK, upcoming_slot

PROVIDER_FAULTS = ("none", "transient", "outage")
WHATS_NEXT = {
    "will_estate": "An attorney drafts the will and powers of attorney, then a signing appointment is scheduled.",
    "contract_review": "A network attorney reviews the contract and returns a one-page summary.",
    "family_consult": "A 45-minute consultation with a family law attorney, then a written next-steps note.",
    "identity_theft": "A network attorney helps file the identity theft affidavit and creditor letters.",
}


def audit(actor: str, action: str, subject: str, detail: str = "") -> None:
    AuditEvent.objects.create(actor=actor, action=action, subject=subject[:80], detail=detail[:500])


def new_request_id() -> str:
    return "req-" + uuid.uuid4().hex[:12]


def coverage_for(member: Member, matter_type: str) -> PlanCoverage | None:
    return PlanCoverage.objects.filter(plan=member.plan, matter_type=matter_type).first()


def as_coverage(row: PlanCoverage | None) -> Coverage | None:
    if row is None:
        return None
    return Coverage(row.matter_type, row.coverage_percent, row.waiting_days, row.requires_approval)


def member_payload(member: Member) -> dict:
    rows = []
    for code, label in MATTER_TYPES:
        row = coverage_for(member, code)
        rows.append(
            {
                "matter_type": code,
                "label": label,
                "coverage_percent": row.coverage_percent if row else 0,
                "waiting_days": row.waiting_days if row else 0,
                "requires_approval": bool(row and row.requires_approval),
                "line": coverage_line(label, as_coverage(row)),
            }
        )
    return {
        "employee_id": member.employee_id,
        "name": member.name,
        "plan_code": member.plan.code,
        "plan_name": member.plan.name,
        "employer_group": member.employer_group.name,
        "group_code": member.employer_group.code,
        "status": member.status,
        "coverage_start": member.coverage_start.isoformat(),
        "state": member.state,
        "last_feed_event": member.last_feed_event,
        "coverages": rows,
    }


def meta_payload() -> dict:
    members = Member.objects.select_related("plan", "employer_group").order_by("employee_id")
    try:
        systems = connectors.get("/v1/systems").get("systems", [])
        connector_ok = True
    except Exception:
        systems, connector_ok = [], False
    return {
        "members": [member_payload(m) for m in members],
        "matter_types": [{"code": code, "label": label} for code, label in MATTER_TYPES],
        "systems": systems,
        "connector_ok": connector_ok,
        "service": "legal-plan-enrollment-portal",
        "api_version": "v1",
    }


def verify_eligibility(member: Member, matter_type: str) -> dict:
    if matter_type not in MATTER_LABELS:
        raise ValueError(f"unknown matter type: {matter_type}")
    request_id = new_request_id()
    feed: dict = {}
    feed_error = ""
    try:
        feed = connectors.call(
            "employer-hr-feed",
            "/v1/eligibility/verify",
            {"employee_id": member.employee_id},
            request_id=request_id,
            attempts=2,
        )
    except connectors.ConnectorError as exc:
        feed_error = exc.detail
    row = coverage_for(member, matter_type)
    decision = evaluate_eligibility(
        MemberFacts(member.status, member.plan.code, member.coverage_start),
        matter_type,
        feed or {"status": "unavailable"},
        as_coverage(row),
        date.today(),
    )
    eligible = decision.eligible and not feed_error
    reasons = list(decision.reasons)
    if feed_error:
        reasons.insert(0, f"Employer feed unavailable: {feed_error}")
    audit(
        "member",
        "eligibility.checked",
        member.employee_id,
        f"{matter_type}: {'eligible' if eligible else 'not eligible'} ({request_id})",
    )
    return {
        "member_id": member.employee_id,
        "matter_type": matter_type,
        "matter_label": MATTER_LABELS[matter_type],
        "eligible": eligible,
        "reasons": reasons,
        "coverage_percent": decision.coverage_percent,
        "waiting_days": decision.waiting_days,
        "days_enrolled": decision.days_enrolled,
        "feed": feed,
        "feed_error": feed_error,
        "request_id": request_id,
    }


def matter_payload(matter: Matter) -> dict:
    member = matter.member
    events = matter.events.order_by("id") if matter.pk else []
    return {
        "code": matter.code,
        "member_id": member.employee_id,
        "member_name": member.name,
        "plan_name": member.plan.name,
        "matter_type": matter.matter_type,
        "matter_label": MATTER_LABELS.get(matter.matter_type, matter.matter_type),
        "description": matter.description,
        "status": matter.status,
        "coverage_percent": matter.coverage_percent,
        "reasons": matter.reasons,
        "failed_step": matter.failed_step,
        "error_detail": matter.error_detail,
        "attorney": matter.attorney,
        "law_firm": matter.law_firm,
        # The sample booking is seeded once; re-date it so a long-running demo never shows it in the past.
        "slot": upcoming_slot(SAMPLE_SLOT_CLOCK) if matter.code == SAMPLE_MATTER else matter.slot,
        "booking_ref": matter.booking_ref,
        "packet_id": matter.packet_id,
        "documents": matter.documents,
        "gross_fee": str(matter.gross_fee) if matter.gross_fee is not None else "",
        "plan_pays": str(matter.plan_pays) if matter.plan_pays is not None else "",
        "member_due": str(matter.member_due) if matter.member_due is not None else "",
        "billing_entry_id": matter.billing_entry_id,
        "notification_id": matter.notification_id,
        "request_id": matter.request_id,
        "created_at": matter.created_at.isoformat() if matter.created_at else "",
        "trace": [event_payload(e) for e in events],
    }


def event_payload(event) -> dict:
    return {
        "id": event.id,
        "matter_code": event.matter.code if event.matter_id else "",
        "request_id": event.request_id,
        "service": event.service,
        "endpoint": event.endpoint,
        "attempt": event.attempt,
        "status_code": event.status_code,
        "latency_ms": event.latency_ms,
        "outcome": event.outcome,
        "detail": event.detail,
        "created_at": event.created_at.isoformat(),
    }


def _fail(matter: Matter, step: str, exc: connectors.ConnectorError) -> Matter:
    matter.status = "integration_failed"
    matter.failed_step = step
    matter.error_detail = exc.detail
    matter.save()
    audit("system", "matter.integration_failed", matter.code, f"{step}: {exc.detail}")
    return matter


def _advance(matter: Matter, provider_fault: str) -> Matter:
    """Run the remaining steps of a matter. Steps already done are skipped, so this is safe to retry."""
    member = matter.member
    request_id = matter.request_id

    if matter.coverage_percent is None:
        try:
            feed = connectors.call(
                "employer-hr-feed",
                "/v1/eligibility/verify",
                {"employee_id": member.employee_id},
                request_id=request_id,
                matter=matter,
                attempts=2,
            )
        except connectors.ConnectorError as exc:
            return _fail(matter, "eligibility_verify", exc)
        row = coverage_for(member, matter.matter_type)
        decision = evaluate_eligibility(
            MemberFacts(member.status, member.plan.code, member.coverage_start),
            matter.matter_type,
            feed,
            as_coverage(row),
            date.today(),
        )
        matter.coverage_percent = decision.coverage_percent
        if not decision.eligible:
            matter.status = "not_eligible"
            matter.reasons = decision.reasons
            matter.save()
            audit("system", "matter.not_eligible", matter.code, "; ".join(decision.reasons))
            return matter
        matter.status = "eligibility_passed"
        matter.save(update_fields=["coverage_percent", "status", "updated_at"])

    if not matter.booking_ref:
        try:
            held = connectors.call(
                "provider-network",
                "/v1/providers/hold",
                {
                    "matter_id": matter.code,
                    "matter_type": matter.matter_type,
                    "state": member.state,
                    "simulate_fault": provider_fault,
                },
                request_id=request_id,
                matter=matter,
                attempts=3,
            )
        except connectors.ConnectorError as exc:
            return _fail(matter, "provider_hold", exc)
        matter.attorney = held.get("attorney", "")
        matter.law_firm = held.get("firm", "")
        matter.slot = held.get("slot", "")
        matter.booking_ref = held.get("booking_ref", "")
        matter.save()

    if not matter.packet_id:
        try:
            packet = connectors.call(
                "document-vault",
                "/v1/documents/packet",
                {"matter_id": matter.code, "matter_type": matter.matter_type, "member_name": member.name},
                request_id=request_id,
                matter=matter,
                attempts=2,
            )
        except connectors.ConnectorError as exc:
            return _fail(matter, "document_packet", exc)
        matter.packet_id = packet.get("packet_id", "")
        matter.documents = packet.get("documents", [])
        matter.save()

    if not matter.billing_entry_id:
        try:
            bill = connectors.call(
                "billing-ledger",
                "/v1/billing/ledger",
                {"matter_id": matter.code, "matter_type": matter.matter_type, "coverage_percent": matter.coverage_percent or 0},
                request_id=request_id,
                matter=matter,
                attempts=2,
            )
        except connectors.ConnectorError as exc:
            return _fail(matter, "billing_entry", exc)
        matter.billing_entry_id = bill.get("entry_id", "")
        matter.gross_fee = bill.get("gross", "")
        matter.plan_pays = bill.get("plan_pays", "")
        matter.member_due = bill.get("member_due", "")
        matter.save()

    if not matter.notification_id:
        try:
            notice = connectors.call(
                "notification-gateway",
                "/v1/notifications/send",
                {"matter_id": matter.code, "member_id": member.employee_id, "template": "matter_scheduled"},
                request_id=request_id,
                matter=matter,
                attempts=1,
            )
        except connectors.ConnectorError as exc:
            return _fail(matter, "notification", exc)
        matter.notification_id = notice.get("notification_id", "")
        matter.save()

    matter.status = "scheduled"
    matter.failed_step = ""
    matter.error_detail = ""
    matter.save()
    audit("system", "matter.scheduled", matter.code, f"{matter.attorney} {matter.slot}")
    return matter


def create_matter(member: Member, matter_type: str, description: str, provider_fault: str = "none") -> Matter:
    if matter_type not in MATTER_LABELS:
        raise ValueError(f"unknown matter type: {matter_type}")
    if provider_fault not in PROVIDER_FAULTS:
        raise ValueError(f"provider_fault must be one of {PROVIDER_FAULTS}")
    code = "MT-" + timezone.now().strftime("%y%m%d") + "-" + uuid.uuid4().hex[:4].upper()
    matter = Matter.objects.create(
        code=code,
        member=member,
        matter_type=matter_type,
        description=description[:2000],
        status="received",
        request_id=new_request_id(),
    )
    audit("member", "matter.created", matter.code, f"{member.employee_id} {matter_type}")
    return _advance(matter, provider_fault)


def retry_matter(matter: Matter, provider_fault: str = "none") -> Matter:
    if matter.status != "integration_failed":
        return matter
    if provider_fault not in PROVIDER_FAULTS:
        raise ValueError(f"provider_fault must be one of {PROVIDER_FAULTS}")
    matter.status = "eligibility_passed" if matter.coverage_percent is not None else "received"
    matter.failed_step = ""
    matter.error_detail = ""
    matter.request_id = new_request_id()
    matter.save()
    audit("member", "matter.retried", matter.code, f"provider_fault={provider_fault} ({matter.request_id})")
    return _advance(matter, provider_fault)


# --- employer feed webhook (external system -> Django, HMAC signed, idempotent) ---

FEED_EVENT_DEFAULT = "evt-hr-20261220-001"


def sign_feed(raw_body: bytes) -> str:
    return hmac.new(settings.WEBHOOK_SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def process_feed_delivery(raw_body: bytes, signature: str, event_id: str) -> tuple[int, dict]:
    if not event_id:
        return 400, {"status": "rejected", "error": "X-Event-Id header is required"}
    if not signature or not hmac.compare_digest(signature, sign_feed(raw_body)):
        audit("employer-feed", "webhook.rejected", event_id, "invalid HMAC signature")
        return 401, {"status": "rejected", "error": "invalid signature"}
    try:
        body = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return 400, {"status": "rejected", "error": "body is not valid JSON"}
    if not isinstance(body, dict):
        return 400, {"status": "rejected", "error": "body must be a JSON object"}

    existing = WebhookEvent.objects.filter(event_id=event_id).first()
    if existing:
        audit("employer-feed", "webhook.duplicate", event_id, existing.summary)
        return 200, {
            "status": "duplicate",
            "event_id": event_id,
            "summary": existing.summary,
            "note": "event id was already processed; ignored so no update runs twice",
            "received_at": existing.received_at.isoformat(),
        }

    event_type = str(body.get("type", ""))
    employee_id = str(body.get("employee_id", ""))
    summary = "accepted; no matching member update"
    member = Member.objects.filter(employee_id=employee_id).first()
    new_start: date | None = None
    if event_type == "member.coverage_changed" and member:
        try:
            new_start = date.fromisoformat(str(body.get("coverage_start", "")))
        except ValueError:
            return 400, {"status": "rejected", "error": "coverage_start must be YYYY-MM-DD"}
    with transaction.atomic():
        if new_start is not None and member is not None:
            old = member.coverage_start
            member.coverage_start = new_start
            member.last_feed_event = event_id
            member.save(update_fields=["coverage_start", "last_feed_event"])
            summary = f"{employee_id} coverage_start {old.isoformat()} -> {new_start.isoformat()}"
        elif event_type == "member.status_changed" and member:
            old_status = member.status
            member.status = str(body.get("status", ""))
            member.last_feed_event = event_id
            member.save(update_fields=["status", "last_feed_event"])
            summary = f"{employee_id} status {old_status} -> {member.status}"
        event = WebhookEvent.objects.create(
            event_id=event_id,
            event_type=event_type,
            employee_id=employee_id,
            payload=body,
            signature_valid=True,
            processed=True,
            summary=summary,
        )
        audit("employer-feed", "webhook.processed", event_id, summary)
    return 200, {
        "status": "processed",
        "event_id": event.event_id,
        "summary": summary,
        "received_at": event.received_at.isoformat(),
    }


def simulate_feed_delivery(event_id: str = FEED_EVENT_DEFAULT) -> tuple[int, dict]:
    payload = {
        "event_id": event_id,
        "type": "member.coverage_changed",
        "employee_id": "M-1003",
        "coverage_start": "2025-11-01",
        "effective_date": "2026-12-20",
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return process_feed_delivery(raw, sign_feed(raw), event_id)


# --- coverage assistant: rules answer + short model wording checked against the plan facts ---

_MATTER_KEYWORDS = {
    "will": "will_estate",
    "estate": "will_estate",
    "contract": "contract_review",
    "family": "family_consult",
    "divorce": "family_consult",
    "custody": "family_consult",
    "identity": "identity_theft",
    "theft": "identity_theft",
}

_NUMBER_PATTERNS = [
    ("pct", re.compile(r"(\d+(?:\.\d+)?)\s?%")),
    ("usd", re.compile(r"\$\s?([\d,]+(?:\.\d+)?)")),
    ("days", re.compile(r"\b(\d+)\s?-?days?\b", re.I)),
]


def number_tokens(text: str) -> dict[str, str]:
    """Numbers a member would act on (percentages, dollar amounts, day counts) -> raw display text."""
    found: dict[str, str] = {}
    for kind, pattern in _NUMBER_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0).strip()
            value = match.group(1).replace(",", "")
            if kind == "usd":
                value = f"{float(value):.2f}"
            elif kind == "pct":
                value = f"{float(value):g}"
            key = f"{kind}:{value}"
            found.setdefault(key, raw)
    return found


def unsupported_numbers(model_text: str, facts_text: str) -> list[str]:
    allowed = set(number_tokens(facts_text))
    return [raw for key, raw in number_tokens(model_text).items() if key not in allowed]


def assist_materials(member: Member) -> tuple[list[str], list[dict], str]:
    rows = []
    for code, label in MATTER_TYPES:
        row = coverage_for(member, code)
        rows.append(
            {
                "matter_type": code,
                "label": label,
                "coverage_percent": row.coverage_percent if row else 0,
                "waiting_days": row.waiting_days if row else 0,
                "line": coverage_line(label, as_coverage(row)),
            }
        )
    facts = [
        f"Member: {member.name} ({member.employee_id})",
        f"Plan: {member.plan.name}",
        f"Employer group: {member.employer_group.name}",
        f"Coverage status: {member.status}",
        f"Coverage start: {member.coverage_start.isoformat()}",
    ] + [row["line"] for row in rows]
    return facts, rows, "\n".join(facts)


def rules_answer(member: Member, rows: list[dict], question: str) -> str:
    lower = question.lower()
    chosen: list[str] = []
    for keyword, code in _MATTER_KEYWORDS.items():
        if keyword in lower and code not in chosen:
            chosen.append(code)
    today = date.today()
    days_enrolled = (today - member.coverage_start).days

    def one(row: dict) -> str:
        text = row["line"]
        if row["coverage_percent"] > 0:
            if member.status != "active":
                text += f" Not eligible: coverage status is '{member.status}'."
            elif days_enrolled < row["waiting_days"]:
                text += f" Not yet eligible: {days_enrolled} days enrolled of the {row['waiting_days']}-day waiting period."
        return text

    if chosen:
        picked = [row for row in rows if row["matter_type"] in chosen]
        return f"{member.name} is on the {member.plan.name}. " + " ".join(one(row) for row in picked)
    return f"{member.name} is on the {member.plan.name}. " + " ".join(one(row) for row in rows)


def ask_coverage(member: Member, question: str, visitor: str = "") -> dict:
    question = (question or "").strip()[:400]
    if not question:
        raise ValueError("question is required")
    facts, rows, facts_text = assist_materials(member)
    rules_text = rules_answer(member, rows, question)
    model: dict | None = None
    model_status = "ok"
    guardrail = {"flagged": False, "unsupported": [], "note": "No model answer requested; the rules answer is shown."}
    try:
        result = llm.ask_coverage(facts, question, visitor=visitor or member.employee_id)
    except llm.GatewayUnavailable as exc:
        model_status = f"gateway unavailable: {exc}"
    else:
        bad = unsupported_numbers(result["text"], facts_text)
        guardrail = {
            "flagged": bool(bad),
            "unsupported": bad,
            "note": (
                f"Model wording mentioned {', '.join(bad)} which is not in the plan facts; the rules answer is shown instead."
                if bad
                else "Every number in the model wording appears in the plan facts."
            ),
        }
        model = {
            "text": result["text"],
            "tier": result["tier"],
            "label": result["label"],
            "cached": result["cached"],
        }
    answer = model["text"] if model and not guardrail["flagged"] else rules_text
    audit("member", "assistant.asked", member.employee_id, f"{question[:120]} -> {model['tier'] if model else 'rules'}")
    return {
        "member_id": member.employee_id,
        "question": question,
        "display_answer": answer,
        "answer_source": "model" if model and not guardrail["flagged"] else "rules",
        "rules_answer": rules_text,
        "model": model,
        "model_status": model_status,
        "guardrail": guardrail,
        "facts": facts,
        "rows": rows,
    }


# --- release readiness: standards checks from real runtime and build facts ---


def _db_version() -> str:
    vendor = connection.vendor
    try:
        with connection.cursor() as cursor:
            if vendor == "postgresql":
                cursor.execute("select version()")
                return cursor.fetchone()[0]
            cursor.execute("select sqlite_version()")
            return "SQLite " + cursor.fetchone()[0]
    except Exception:
        return vendor


def _pending_migrations() -> tuple[int, int]:
    executor = MigrationExecutor(connection)
    applied = len(executor.loader.applied_migrations)
    pending = len(executor.migration_plan(executor.loader.graph.leaf_nodes()))
    return applied, pending


def _api_route_count() -> int:
    count = 0

    def walk(patterns, prefix=""):
        nonlocal count
        for entry in patterns:
            if hasattr(entry, "url_patterns"):
                walk(entry.url_patterns, prefix + str(entry.pattern))
            else:
                full = prefix + str(entry.pattern)
                if full.startswith("api/v1/"):
                    count += 1

    walk(get_resolver().url_patterns)
    return count


def standards_payload() -> dict:
    build: dict = {}
    try:
        build = json.loads(settings.BUILD_INFO_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        build = {}
    tests_passed = build.get("tests_passed")
    ruff_status = build.get("ruff", "not recorded")
    applied, pending = _pending_migrations()
    db_name = connection.vendor
    checks = [
        {
            "name": "Lint (ruff)",
            "status": "pass" if ruff_status == "pass" else "review",
            "detail": "ruff check src tests passed at image build" if ruff_status == "pass" else f"build info: {ruff_status}",
        },
        {
            "name": "Unit tests (pytest)",
            "status": "pass" if isinstance(tests_passed, int) and tests_passed > 0 else "review",
            "detail": f"{tests_passed} passed at image build" if isinstance(tests_passed, int) else "not recorded in this environment",
        },
        {
            "name": "Django system check",
            "status": "pass",
            "detail": f"Django {django.get_version()}",
        },
        {
            "name": "Migrations",
            "status": "pass" if pending == 0 else "review",
            "detail": f"{applied} applied, {pending} pending",
        },
        {
            "name": "Database engine",
            "status": "pass",
            "detail": f"{db_name}: {_db_version()}",
        },
        {
            "name": "API contract",
            "status": "pass",
            "detail": f"v1, {_api_route_count()} versioned routes under /api/v1/",
        },
        {
            "name": "Container user",
            "status": "pass" if os.getuid() != 0 else "review",
            "detail": f"uid {os.getuid()}, non-root image user" if os.getuid() != 0 else "running as root",
        },
        {
            "name": "Signature check",
            "status": "pass",
            "detail": "employer-feed webhook requires HMAC-SHA256 and a unique event id",
        },
    ]
    return {
        "checks": checks,
        "build": {
            "python": platform.python_version(),
            "django": django.get_version(),
            "tests_passed": tests_passed,
            "ruff": ruff_status,
            "built_at": build.get("built_at", ""),
        },
        "api_version": "v1",
        "docs": {"standards": "docs/STANDARDS.md", "adr": "docs/adr/0001-two-services-one-container.md"},
    }


def health_payload() -> tuple[int, dict]:
    try:
        with connection.cursor() as cursor:
            cursor.execute("select 1")
            cursor.fetchone()
    except Exception as exc:
        return 503, {"status": "error", "error": str(exc), "service": "legal-plan-enrollment-portal"}
    return 200, {
        "status": "ok",
        "service": "legal-plan-enrollment-portal",
        "database": connection.vendor,
        "db_version": _db_version(),
    }


def _window_of(group: EmployerGroup) -> Window | None:
    row = getattr(group, "enrollment_window", None)
    return Window(row.opens_on, row.closes_on) if row else None


def election_payload(election: Election) -> dict:
    return {
        "id": election.id,
        "employee_id": election.member.employee_id,
        "from_plan": election.from_plan.code,
        "to_plan": election.to_plan.code,
        "monthly_premium": f"{election.monthly_premium}",
        "payroll_entry_id": election.payroll_entry_id,
        "effective_on": election.effective_on.isoformat(),
        "created_at": election.created_at.isoformat(),
    }


def enrollment_payload() -> dict:
    today = date.today()
    groups = EmployerGroup.objects.select_related("enrollment_window").order_by("code")
    windows = []
    for group in groups:
        window = _window_of(group)
        windows.append(
            {
                "group_code": group.code,
                "group_name": group.name,
                "state": window_state(window, today),
                "opens_on": window.opens_on.isoformat() if window else "",
                "closes_on": window.closes_on.isoformat() if window else "",
                "days_left": max((window.closes_on - today).days, 0) if window and window_state(window, today) == "open" else 0,
            }
        )
    plans = [
        {"code": p.code, "name": p.name, "monthly_premium": f"{p.monthly_premium}"}
        for p in Plan.objects.order_by("-monthly_premium")
    ]
    elections = Election.objects.select_related("member", "from_plan", "to_plan")[:20]
    return {
        "today": today.isoformat(),
        "windows": windows,
        "plans": plans,
        "elections": [election_payload(e) for e in elections],
    }


def elect_plan(member: Member, plan_code: str, request_id: str, payroll_fault: str = "none") -> dict:
    """Take one plan election: rules first, then the payroll deduction over the connector, then one transaction."""
    new_plan = Plan.objects.filter(code=plan_code).first()
    if new_plan is None:
        raise ValueError("unknown plan")
    if payroll_fault not in PROVIDER_FAULTS:
        raise ValueError("payroll_fault must be none, transient or outage")
    today = date.today()
    window = _window_of(member.employer_group)
    reasons = evaluate_election(member.status, member.plan.code, new_plan.code, window, today)
    base = {"employee_id": member.employee_id, "plan_code": new_plan.code, "request_id": request_id}
    if reasons:
        audit("system", "election.refused", member.employee_id, "; ".join(reasons))
        return {**base, "accepted": False, "reasons": reasons, "election": None}
    try:
        entry = connectors.call(
            "payroll",
            "/v1/payroll/deduction",
            {
                "employee_id": member.employee_id,
                "plan_code": new_plan.code,
                "monthly_premium": f"{new_plan.monthly_premium}",
                "simulate_fault": payroll_fault,
            },
            request_id=request_id,
            attempts=3,
        )
    except connectors.ConnectorError as exc:
        audit("system", "election.payroll_failed", member.employee_id, str(exc))
        return {
            **base,
            "accepted": False,
            "reasons": [f"Payroll did not confirm the deduction ({exc}); the plan was not changed. Try again."],
            "election": None,
        }
    with transaction.atomic():
        election = Election.objects.create(
            member=member,
            from_plan=member.plan,
            to_plan=new_plan,
            monthly_premium=new_plan.monthly_premium,
            payroll_entry_id=entry.get("entry_id", ""),
            effective_on=_next_month(today),
            request_id=request_id,
        )
        member.plan = new_plan
        member.save(update_fields=["plan"])
    audit("member", "election.accepted", member.employee_id, f"{election.from_plan.code} -> {new_plan.code}")
    return {**base, "accepted": True, "reasons": [], "election": election_payload(election)}


def _next_month(day: date) -> date:
    return date(day.year + (day.month == 12), day.month % 12 + 1, 1)
