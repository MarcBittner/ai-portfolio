from django.db import models


class LegacyRecord(models.Model):
    """Stand-in for a row exported from the old distributed system; values stay as the old system wrote them."""

    legacy_id = models.CharField(max_length=16, primary_key=True)
    shard = models.CharField(max_length=8)
    name_raw = models.CharField(max_length=120)
    dob_raw = models.CharField(max_length=16)
    country = models.CharField(max_length=2)
    visa_class = models.CharField(max_length=4)
    status_code = models.CharField(max_length=1)
    filed_raw = models.CharField(max_length=8)
    passport_expiry_raw = models.CharField(max_length=16)
    stay_days = models.IntegerField()
    prior_denials = models.IntegerField()
    sponsor = models.CharField(max_length=1, blank=True)


class Application(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        DENIED = "denied"
        REFERRED = "referred"

    legacy_id = models.CharField(max_length=16, unique=True)
    given_name = models.CharField(max_length=60)
    family_name = models.CharField(max_length=60)
    birth_date = models.DateField()
    country = models.CharField(max_length=2)
    category = models.CharField(max_length=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    filed_on = models.DateField()
    passport_expiry = models.DateField()
    stay_days = models.PositiveIntegerField()
    prior_denials = models.PositiveSmallIntegerField()
    has_sponsor = models.BooleanField()
    legacy_status = models.CharField(max_length=1)
    source_checksum = models.CharField(max_length=64)

    class Meta:
        indexes = [models.Index(fields=["status", "id"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(stay_days__lte=3650), name="stay_days_sane"),
        ]


class Decision(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="decisions")
    outcome = models.CharField(max_length=10)
    reasons = models.JSONField(default=list)
    rule_version = models.CharField(max_length=16)
    source_checksum = models.CharField(max_length=64)
    decided_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Quarantine(models.Model):
    legacy_id = models.CharField(max_length=16, primary_key=True)
    reason = models.CharField(max_length=200)
    source_checksum = models.CharField(max_length=64)


class SyncRun(models.Model):
    started_at = models.DateTimeField(auto_now_add=True)
    inserted = models.IntegerField(default=0)
    updated = models.IntegerField(default=0)
    unchanged = models.IntegerField(default=0)
    quarantined = models.IntegerField(default=0)
