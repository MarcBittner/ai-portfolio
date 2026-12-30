from django.db import models


class Applicant(models.Model):
    ref = models.CharField(max_length=8, unique=True)
    licence_class = models.CharField(max_length=1)
    years_licensed = models.PositiveSmallIntegerField()
    failed_drug_test = models.BooleanField(default=False)

    class Meta:
        ordering = ["ref"]


class Event(models.Model):
    applicant = models.ForeignKey(Applicant, related_name="events", on_delete=models.CASCADE)
    kind = models.CharField(max_length=16)
    months_ago = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["months_ago", "id"]
        indexes = [models.Index(fields=["applicant", "months_ago"])]


class Job(models.Model):
    applicant = models.ForeignKey(Applicant, related_name="jobs", on_delete=models.CASCADE)
    started_months_ago = models.PositiveSmallIntegerField()
    ended_months_ago = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["-started_months_ago", "id"]
