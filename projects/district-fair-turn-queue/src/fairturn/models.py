from django.db import models

CLOCK = models.Func(function="clock_timestamp", output_field=models.DateTimeField())


class Run(models.Model):
    token = models.TextField()
    setting = models.TextField()
    status = models.TextField(default="waiting")
    created_at = models.DateTimeField(auto_now_add=True)
    result = models.JSONField(null=True)

    class Meta:
        managed = False
        db_table = "run"


class Pupil(models.Model):
    run_id = models.BigIntegerField()
    district_id = models.IntegerField()
    pupil_number = models.BigIntegerField()
    full_name = models.TextField()
    grade = models.IntegerField()

    class Meta:
        managed = False
        db_table = "pupil"


class Application(models.Model):
    run_id = models.BigIntegerField()
    district_id = models.IntegerField()
    pupil = models.ForeignKey(Pupil, on_delete=models.DO_NOTHING)
    client_key = models.TextField()
    school = models.TextField()
    received_at = models.DateTimeField(db_default=CLOCK)
    started_at = models.DateTimeField(null=True)
    confirmed_at = models.DateTimeField(null=True)

    class Meta:
        managed = False
        db_table = "application"


class Confirmation(models.Model):
    run_id = models.BigIntegerField()
    district_id = models.IntegerField()
    application = models.ForeignKey(Application, on_delete=models.DO_NOTHING)
    message = models.TextField()
    written_at = models.DateTimeField(db_default=CLOCK)

    class Meta:
        managed = False
        db_table = "confirmation"
