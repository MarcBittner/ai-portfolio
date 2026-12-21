from django.db import models


class StateRule(models.Model):
    """One row per state and DC, holding the parameters the screening rules read."""

    state = models.CharField(max_length=2, primary_key=True)
    name = models.CharField(max_length=40)
    min_shelf_life_days = models.PositiveSmallIntegerField()
    accepts_interstate = models.BooleanField()
    controlled_allowed = models.BooleanField()
    cold_chain_carrier_required = models.BooleanField()
    donor_registration_required = models.BooleanField()
    profile = models.CharField(max_length=32)
    rule_version = models.CharField(max_length=16, default="2026.12")


class Sku(models.Model):
    sku_id = models.CharField(max_length=16, primary_key=True)
    ndc = models.CharField(max_length=24)
    name = models.CharField(max_length=80, db_index=True)
    form = models.CharField(max_length=32)
    strength = models.CharField(max_length=24)
    controlled = models.BooleanField(default=False)
    cold_chain = models.BooleanField(default=False)
    recalled = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["name", "sku_id"])]


class Donation(models.Model):
    class Status(models.TextChoices):
        INTAKE = "intake"
        SCREENED = "screened"
        REJECTED = "rejected"

    reference = models.CharField(max_length=16, unique=True)
    donor_name = models.CharField(max_length=120)
    donor_state = models.CharField(max_length=2)
    destination_state = models.CharField(max_length=2)
    donor_registered = models.BooleanField(default=True)
    contact_role = models.CharField(max_length=60, default="Pharmacy Operations")
    intake_channel = models.CharField(max_length=16, default="portal")
    submitted_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.INTAKE)
    screened_at = models.DateTimeField(null=True, blank=True)
    rule_version = models.CharField(max_length=16, blank=True)
    source_checksum = models.CharField(max_length=64, blank=True)

    class Meta:
        indexes = [models.Index(fields=["status", "id"])]


class DonationLine(models.Model):
    class Recert(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"

    donation = models.ForeignKey(Donation, on_delete=models.CASCADE, related_name="lines")
    line_no = models.PositiveSmallIntegerField()
    sku = models.ForeignKey(Sku, on_delete=models.PROTECT, related_name="lines")
    lot = models.CharField(max_length=24)
    expires_on = models.DateField()
    quantity = models.PositiveIntegerField()
    storage = models.CharField(max_length=16, default="ambient")
    cold_chain_validated = models.BooleanField(default=True)
    screen_outcome = models.CharField(max_length=12, blank=True)
    recert_status = models.CharField(max_length=10, choices=Recert.choices, default=Recert.PENDING)
    recertified_by = models.CharField(max_length=80, blank=True)
    recertified_at = models.DateTimeField(null=True, blank=True)
    recert_note = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["donation", "line_no"], name="donation_line_no_unique"),
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name="line_quantity_positive"),
            models.CheckConstraint(condition=models.Q(quantity__lte=10000), name="line_quantity_sane"),
        ]
        indexes = [models.Index(fields=["recert_status", "id"])]


class ScreeningRun(models.Model):
    """One stored screening result for a donation; results holds per-line checks and fingerprints."""

    donation = models.ForeignKey(Donation, on_delete=models.CASCADE, related_name="screening_runs")
    source_checksum = models.CharField(max_length=64)
    rule_version = models.CharField(max_length=16)
    summary = models.JSONField(default=dict)
    results = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["donation", "id"])]


class PartnerMessage(models.Model):
    partner = models.CharField(max_length=20)
    direction = models.CharField(max_length=10, default="inbound")
    message_type = models.CharField(max_length=60)
    reference = models.CharField(max_length=40)
    masked_payload = models.JSONField(default=dict)
    masked_fields = models.JSONField(default=list)
    raw_identifier_count = models.PositiveSmallIntegerField(default=0)
    checks = models.JSONField(default=list)
    status = models.CharField(max_length=12, default="accepted")
    rejection_reason = models.CharField(max_length=160, blank=True)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["partner", "reference"], name="partner_message_reference_unique"),
        ]


class AuditEvent(models.Model):
    kind = models.CharField(max_length=48)
    detail = models.JSONField(default=dict)
    prev_hash = models.CharField(max_length=64)
    hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
