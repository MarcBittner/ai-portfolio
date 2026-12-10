from django.db import models


class Pharmacy(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)


class Claim(models.Model):
    OPEN, PAID, SCHEDULED, WAITING = "open", "paid", "scheduled", "waiting"

    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.CASCADE, related_name="claims")
    ref = models.CharField(max_length=16)
    patient = models.CharField(max_length=60)
    drug = models.CharField(max_length=60)
    plan = models.CharField(max_length=60)
    reject_code = models.CharField(max_length=4)
    facts = models.JSONField(default=dict)
    status = models.CharField(max_length=12, default=OPEN)
    outcome = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["pharmacy", "ref"], name="ref_unique_per_pharmacy")]
        ordering = ["ref"]


class AuditEvent(models.Model):
    claim = models.ForeignKey(Claim, on_delete=models.CASCADE, related_name="events")
    actor = models.CharField(max_length=40)
    action = models.CharField(max_length=40)
    detail = models.TextField(blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
