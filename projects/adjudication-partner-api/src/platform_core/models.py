from django.db import models


class LegacyCase(models.Model):
    """One row on a node of the old distributed system; values stay as the old system wrote them."""

    node = models.CharField(max_length=8)
    case_no = models.IntegerField()
    name_raw = models.CharField(max_length=120)
    dob_raw = models.CharField(max_length=16)
    category = models.CharField(max_length=2)
    status_code = models.CharField(max_length=1)
    stay_days = models.IntegerField()
    version = models.IntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["node", "case_no"], name="legacy_node_case")]


class LegacyChange(models.Model):
    """The old system's change log. `id` is the sequence a catch-up run reads past."""

    node = models.CharField(max_length=8)
    case_no = models.IntegerField()

    class Meta:
        indexes = [models.Index(fields=["node", "id"])]


class Watermark(models.Model):
    node = models.CharField(max_length=8, primary_key=True)
    backfilled_to = models.IntegerField(default=0)
    applied_seq = models.BigIntegerField(default=0)


class Application(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        DENIED = "denied"
        REFERRED = "referred"

    reference = models.CharField(max_length=24, unique=True)
    given_name = models.CharField(max_length=60)
    family_name = models.CharField(max_length=60)
    birth_date = models.DateField()
    category = models.CharField(max_length=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    stay_days = models.IntegerField()
    row_version = models.IntegerField(default=1)
    legacy_version = models.IntegerField(null=True)
    decision_reasons = models.JSONField(default=list)

    class Meta:
        indexes = [models.Index(fields=["id"], condition=models.Q(status="pending"), name="app_pending_queue")]
        constraints = [
            models.CheckConstraint(condition=models.Q(stay_days__gte=1, stay_days__lte=3650), name="stay_days_sane"),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "approved", "denied", "referred"]), name="status_known"
            ),
        ]


class Outbox(models.Model):
    """Platform decisions waiting to be written back, committed in the same transaction as the decision."""

    application = models.ForeignKey(Application, on_delete=models.CASCADE)
    status_code = models.CharField(max_length=1)
    expected_legacy_version = models.IntegerField()
    delivered = models.BooleanField(default=False)


class Conflict(models.Model):
    reference = models.CharField(max_length=24, unique=True)
    platform_status = models.CharField(max_length=10)
    legacy_status = models.CharField(max_length=10)


class Quarantine(models.Model):
    reference = models.CharField(max_length=24, primary_key=True)
    reason = models.CharField(max_length=200)


class IdempotencyKey(models.Model):
    key = models.CharField(max_length=80, primary_key=True)
    request_hash = models.CharField(max_length=64)
    reference = models.CharField(max_length=24)
