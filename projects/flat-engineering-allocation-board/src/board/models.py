from django.db import models


class Decision(models.Model):
    """One recorded allocation: who sat where, how many agent lanes, and why."""

    reason = models.CharField(max_length=200)
    plan = models.JSONField()
    on_track = models.IntegerField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-id",)
