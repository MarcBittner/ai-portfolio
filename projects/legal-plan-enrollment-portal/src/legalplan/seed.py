"""Synthetic sample data: three employer groups, three plans, five members and one preloaded matter."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction

from .models import (
    AuditEvent,
    Election,
    EmployerGroup,
    EnrollmentWindow,
    IntegrationEvent,
    Matter,
    Member,
    Plan,
    PlanCoverage,
    WebhookEvent,
)

GROUPS = [
    ("NWL-100", "Northwind Logistics"),
    ("RVH-200", "Riverside Health"),
    ("HPR-300", "Harbor & Pine Retail"),
]

PLANS = [("GOLD", "Gold Legal Plan"), ("SILVER", "Silver Legal Plan"), ("BRONZE", "Bronze Legal Plan")]
PREMIUMS = {"GOLD": Decimal("21.50"), "SILVER": Decimal("14.00"), "BRONZE": Decimal("8.25")}
WINDOWS = {"NWL-100": (-10, 20), "RVH-200": (-25, 5), "HPR-300": (-40, -3)}

SAMPLE_MATTER = "MT-SAMPLE-01"
SAMPLE_SLOT_CLOCK = "10:00 CT"

COVERAGE = {
    "GOLD": {
        "will_estate": (100, 0, False),
        "contract_review": (100, 0, False),
        "family_consult": (80, 0, False),
        "identity_theft": (100, 0, False),
    },
    "SILVER": {
        "will_estate": (80, 30, False),
        "contract_review": (100, 0, False),
        "family_consult": (50, 30, False),
        "identity_theft": (100, 0, False),
    },
    "BRONZE": {
        "will_estate": (50, 60, False),
        "contract_review": (0, 0, False),
        "family_consult": (0, 0, False),
        "identity_theft": (100, 30, False),
    },
}

MEMBERS = [
    ("M-1001", "Dana Whitfield", "NWL-100", "GOLD", "active", "2025-01-15", "IL"),
    ("M-1002", "Omar Castillo", "NWL-100", "GOLD", "active", "2025-03-01", "TX"),
    ("M-1003", "Priya Raman", "RVH-200", "SILVER", "active", "2026-12-05", "NY"),
    ("M-1004", "Lena Brooks", "HPR-300", "BRONZE", "active", "2024-06-01", "OH"),
    ("M-1005", "Theo Alvarez", "HPR-300", "BRONZE", "terminated", "2024-09-01", "OH"),
]


def upcoming_slot(clock: str) -> str:
    day = date.today() + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return f"{day:%a} {day.day} {day:%b}, {clock}"


@transaction.atomic
def seed_all() -> None:
    IntegrationEvent.objects.all().delete()
    Election.objects.all().delete()
    EnrollmentWindow.objects.all().delete()
    Matter.objects.all().delete()
    AuditEvent.objects.all().delete()
    WebhookEvent.objects.all().delete()
    Member.objects.all().delete()
    PlanCoverage.objects.all().delete()
    Plan.objects.all().delete()
    EmployerGroup.objects.all().delete()

    groups = {code: EmployerGroup.objects.create(code=code, name=name) for code, name in GROUPS}
    plans = {code: Plan.objects.create(code=code, name=name, monthly_premium=PREMIUMS[code]) for code, name in PLANS}
    today = date.today()
    for group_code, (start, end) in WINDOWS.items():
        EnrollmentWindow.objects.create(
            employer_group=groups[group_code], opens_on=today + timedelta(days=start), closes_on=today + timedelta(days=end)
        )
    for plan_code, rules in COVERAGE.items():
        for matter_type, (percent, waiting, approval) in rules.items():
            PlanCoverage.objects.create(
                plan=plans[plan_code],
                matter_type=matter_type,
                coverage_percent=percent,
                waiting_days=waiting,
                requires_approval=approval,
            )
    members = {}
    for employee_id, name, group_code, plan_code, status, start, state in MEMBERS:
        members[employee_id] = Member.objects.create(
            employee_id=employee_id,
            name=name,
            employer_group=groups[group_code],
            plan=plans[plan_code],
            status=status,
            coverage_start=date.fromisoformat(start),
            state=state,
        )

    sample = Matter.objects.create(
        code=SAMPLE_MATTER,
        member=members["M-1001"],
        matter_type="will_estate",
        description="Draft will and powers of attorney after a move",
        status="scheduled",
        coverage_percent=100,
        attorney="Ruth Calloway",
        law_firm="Calloway Elder Law",
        slot=upcoming_slot(SAMPLE_SLOT_CLOCK),
        booking_ref="BK-SAMPLE01",
        packet_id="PK-SAMPLE01",
        documents=["Intake questionnaire", "Draft will", "Durable power of attorney", "Healthcare directive"],
        gross_fee=Decimal("450.00"),
        plan_pays=Decimal("450.00"),
        member_due=Decimal("0.00"),
        billing_entry_id="BL-SAMPLE01",
        notification_id="NT-SAMPLE01",
        request_id="req-sample-01",
    )
    for service, endpoint, detail in [
        ("employer-hr-feed", "/v1/eligibility/verify", "M-1001 accepted"),
        ("provider-network", "/v1/providers/hold", "MT-SAMPLE-01 accepted"),
        ("document-vault", "/v1/documents/packet", "MT-SAMPLE-01 accepted"),
        ("billing-ledger", "/v1/billing/ledger", "MT-SAMPLE-01 accepted"),
        ("notification-gateway", "/v1/notifications/send", "MT-SAMPLE-01 accepted"),
    ]:
        IntegrationEvent.objects.create(
            matter=sample,
            request_id="req-sample-01",
            service=service,
            endpoint=endpoint,
            attempt=1,
            status_code=200,
            latency_ms=12,
            outcome="ok",
            detail=detail,
        )
    AuditEvent.objects.create(actor="seed", action="demo.seeded", subject="sample data", detail="five members, one sample matter")
