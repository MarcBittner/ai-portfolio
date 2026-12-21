from django.db import models


class LegacyUsage(models.Model):
    """A row exported from the old royalty system; every value stays as the old system wrote it."""

    legacy_id = models.CharField(max_length=16, primary_key=True)
    shard = models.CharField(max_length=8)
    service = models.CharField(max_length=16)
    period_raw = models.CharField(max_length=12)
    isrc_raw = models.CharField(max_length=20)
    plays_raw = models.CharField(max_length=12)
    payout_cents = models.IntegerField()


class Usage(models.Model):
    legacy_id = models.CharField(max_length=16, unique=True)
    service = models.CharField(max_length=16)
    period = models.DateField()
    isrc = models.CharField(max_length=12)
    plays = models.PositiveIntegerField()
    legacy_payout_cents = models.IntegerField()
    source_checksum = models.CharField(max_length=64)

    class Meta:
        indexes = [models.Index(fields=["period", "service"]), models.Index(fields=["isrc"])]


class Ownership(models.Model):
    isrc = models.CharField(max_length=12)
    owner = models.CharField(max_length=8)
    pct = models.PositiveSmallIntegerField()

    class Meta:
        unique_together = [("isrc", "owner")]
        constraints = [models.CheckConstraint(condition=models.Q(pct__gte=1, pct__lte=100), name="pct_in_range")]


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


class AllocRun(models.Model):
    period = models.DateField()
    input_checksum = models.CharField(max_length=64)
    rule_version = models.CharField(max_length=16)
    pool_cents = models.BigIntegerField()
    paid_cents = models.BigIntegerField()
    held_cents = models.BigIntegerField()
    escrow_cents = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("period", "input_checksum")]
        ordering = ["-id"]


class Line(models.Model):
    run = models.ForeignKey(AllocRun, on_delete=models.CASCADE, related_name="lines")
    owner = models.CharField(max_length=8)
    amount_cents = models.BigIntegerField()
    status = models.CharField(max_length=8)
    usage_count = models.IntegerField()

    class Meta:
        indexes = [models.Index(fields=["owner"])]
