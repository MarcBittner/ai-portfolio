from django.db import models


class Quote(models.Model):
    visitor = models.CharField(max_length=64, db_index=True)
    customer = models.CharField(max_length=80)
    facts = models.JSONField()
    lines = models.JSONField()
    total = models.IntegerField()
    created = models.DateTimeField(auto_now_add=True)


class Booking(models.Model):
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="days")
    visitor = models.CharField(max_length=64)
    crew = models.CharField(max_length=20)
    day = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["visitor", "crew", "day"], name="one_job_per_crew_per_day")]
