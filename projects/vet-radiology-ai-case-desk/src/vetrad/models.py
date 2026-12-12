from django.db import models


class Practice(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)


class Study(models.Model):
    OPEN, PUBLISHED, WAITING = "open", "published", "waiting"

    practice = models.ForeignKey(Practice, on_delete=models.CASCADE, related_name="studies")
    ref = models.CharField(max_length=16)
    patient = models.CharField(max_length=60)
    study = models.CharField(max_length=60)
    referring = models.CharField(max_length=60)
    flag = models.CharField(max_length=4)
    facts = models.JSONField(default=dict)
    status = models.CharField(max_length=12, default=OPEN)
    outcome = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["practice", "ref"], name="ref_unique_per_practice")]
        ordering = ["ref"]


class AuditEvent(models.Model):
    study = models.ForeignKey(Study, on_delete=models.CASCADE, related_name="events")
    actor = models.CharField(max_length=40)
    action = models.CharField(max_length=40)
    detail = models.TextField(blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
