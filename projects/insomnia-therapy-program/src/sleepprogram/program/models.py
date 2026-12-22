from django.db import models


class Patient(models.Model):
    name = models.CharField(max_length=60)
    sponsor = models.CharField(max_length=60)
    week = models.PositiveSmallIntegerField(default=1)
    window_minutes = models.PositiveSmallIntegerField()
    wake_time = models.CharField(max_length=5, default="06:30")


class SleepNight(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="nights")
    date = models.DateField()
    minutes_in_bed = models.PositiveSmallIntegerField()
    minutes_asleep = models.PositiveSmallIntegerField()
    client_key = models.CharField(max_length=64, unique=True)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(fields=["patient", "date"], name="one_diary_per_night"),
            models.CheckConstraint(
                condition=models.Q(minutes_asleep__lte=models.F("minutes_in_bed")), name="asleep_within_bed"
            ),
        ]


class CheckIn(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="check_ins")
    week = models.PositiveSmallIntegerField()
    isi_answers = models.JSONField()
    isi_score = models.PositiveSmallIntegerField()
    mood_score = models.PositiveSmallIntegerField()
    client_key = models.CharField(max_length=64, unique=True)

    class Meta:
        ordering = ["week"]
        constraints = [models.UniqueConstraint(fields=["patient", "week"], name="one_check_in_per_week")]


class LessonDone(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="lessons")
    week = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["patient", "week"], name="one_lesson_per_week")]


class OperationRecord(models.Model):
    name = models.CharField(max_length=60)
    outcome = models.CharField(max_length=10)
    milliseconds = models.FloatField()
