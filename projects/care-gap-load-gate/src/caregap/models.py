from django.db import models


class Practice(models.Model):
    name = models.CharField(max_length=80)
    town = models.CharField(max_length=60)


class Patient(models.Model):
    practice = models.ForeignKey(Practice, on_delete=models.CASCADE)
    member_id = models.CharField(max_length=12, unique=True)
    name = models.CharField(max_length=60)
    diabetic = models.BooleanField(default=False)
    hypertensive = models.BooleanField(default=False)


class CodeMap(models.Model):
    source_code = models.CharField(max_length=24, unique=True)
    measure = models.CharField(max_length=12)
    added_in_demo = models.BooleanField(default=False)


class Batch(models.Model):
    scenario = models.CharField(max_length=16)
    file_name = models.CharField(max_length=60)
    status = models.CharField(max_length=12, default="held")
    received_at = models.DateTimeField(auto_now_add=True)
    rows_received = models.IntegerField(default=0)
    rows_new = models.IntegerField(default=0)
    rows_duplicate = models.IntegerField(default=0)
    duration_ms = models.IntegerField(default=0)
    checks = models.JSONField(default=list)
    triage = models.JSONField(default=list)
    wrongly_listed = models.IntegerField(default=0)
    note = models.CharField(max_length=200, blank=True)
    sample_history = models.BooleanField(default=False)


class StagedLine(models.Model):
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE)
    claim_key = models.CharField(max_length=24)
    member_id = models.CharField(max_length=12)
    source_code = models.CharField(max_length=24)
    service_date = models.DateField()
    reversal = models.BooleanField(default=False)


class ClaimLine(models.Model):
    claim_key = models.CharField(max_length=24, unique=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    source_code = models.CharField(max_length=24)
    service_date = models.DateField()
    batch = models.ForeignKey(Batch, null=True, on_delete=models.CASCADE)

    class Meta:
        indexes = [models.Index(fields=["patient", "source_code", "service_date"], name="claim_patient_code_date")]


class CareGap(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    measure = models.CharField(max_length=12)
    last_done = models.DateField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["patient", "measure"], name="one_gap_per_measure")]


class AuditEntry(models.Model):
    at = models.DateTimeField(auto_now_add=True)
    text = models.CharField(max_length=200)
