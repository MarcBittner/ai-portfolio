"""Relational model for plans, members, matters, integration traces and the employer-feed inbox."""

from __future__ import annotations

from django.db import models


class EmployerGroup(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)

    def __str__(self) -> str:
        return self.name


class Plan(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=80)
    monthly_premium = models.DecimalField(max_digits=6, decimal_places=2, default=0)

    def __str__(self) -> str:
        return self.name


class EnrollmentWindow(models.Model):
    employer_group = models.OneToOneField(EmployerGroup, on_delete=models.CASCADE, related_name="enrollment_window")
    opens_on = models.DateField()
    closes_on = models.DateField()


class PlanCoverage(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="coverages")
    matter_type = models.CharField(max_length=32)
    coverage_percent = models.IntegerField()
    waiting_days = models.IntegerField(default=0)
    requires_approval = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "matter_type"], name="uniq_plan_matter_type")]


class Member(models.Model):
    employee_id = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    employer_group = models.ForeignKey(EmployerGroup, on_delete=models.PROTECT, related_name="members")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="members")
    status = models.CharField(max_length=24, default="active")
    coverage_start = models.DateField()
    state = models.CharField(max_length=2)
    last_feed_event = models.CharField(max_length=64, blank=True, default="")

    def __str__(self) -> str:
        return f"{self.employee_id} {self.name}"


class Matter(models.Model):
    code = models.CharField(max_length=24, unique=True)
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="matters")
    matter_type = models.CharField(max_length=32)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=32, default="received")
    coverage_percent = models.IntegerField(null=True, blank=True)
    reasons = models.JSONField(default=list, blank=True)
    failed_step = models.CharField(max_length=40, blank=True, default="")
    error_detail = models.TextField(blank=True, default="")
    attorney = models.CharField(max_length=120, blank=True, default="")
    law_firm = models.CharField(max_length=120, blank=True, default="")
    slot = models.CharField(max_length=80, blank=True, default="")
    booking_ref = models.CharField(max_length=40, blank=True, default="")
    packet_id = models.CharField(max_length=40, blank=True, default="")
    documents = models.JSONField(default=list, blank=True)
    gross_fee = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    plan_pays = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    member_due = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    billing_entry_id = models.CharField(max_length=40, blank=True, default="")
    notification_id = models.CharField(max_length=40, blank=True, default="")
    request_id = models.CharField(max_length=40, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class IntegrationEvent(models.Model):
    matter = models.ForeignKey(Matter, null=True, blank=True, on_delete=models.CASCADE, related_name="events")
    request_id = models.CharField(max_length=40)
    service = models.CharField(max_length=40)
    endpoint = models.CharField(max_length=120)
    method = models.CharField(max_length=8, default="POST")
    attempt = models.IntegerField(default=1)
    status_code = models.IntegerField(default=0)
    latency_ms = models.IntegerField(default=0)
    outcome = models.CharField(max_length=16, default="ok")
    detail = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class WebhookEvent(models.Model):
    event_id = models.CharField(max_length=64, unique=True)
    event_type = models.CharField(max_length=64)
    employee_id = models.CharField(max_length=20)
    payload = models.JSONField(default=dict)
    signature_valid = models.BooleanField(default=False)
    processed = models.BooleanField(default=False)
    summary = models.CharField(max_length=200, blank=True, default="")
    received_at = models.DateTimeField(auto_now_add=True)


class AuditEvent(models.Model):
    actor = models.CharField(max_length=64)
    action = models.CharField(max_length=64)
    subject = models.CharField(max_length=80)
    detail = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Election(models.Model):
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="elections")
    from_plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="+")
    to_plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="elections")
    monthly_premium = models.DecimalField(max_digits=6, decimal_places=2)
    payroll_entry_id = models.CharField(max_length=40)
    effective_on = models.DateField()
    request_id = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
