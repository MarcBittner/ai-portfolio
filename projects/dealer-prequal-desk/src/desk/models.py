from django.db import models


class Program(models.Model):
    name = models.CharField(max_length=80)
    brand = models.CharField(max_length=40, blank=True)  # blank: any brand
    unit_types = models.JSONField()
    min_score = models.IntegerField()
    max_advance_pct = models.IntegerField()
    max_payment_pct = models.IntegerField()
    apr = models.DecimalField(max_digits=5, decimal_places=2)
    max_term = models.IntegerField()


class Application(models.Model):
    PREQUALIFIED = "prequalified"
    DECLINED = "declined"
    DOCUMENTS = "documents"
    FUNDED = "funded"

    key = models.CharField(max_length=64, unique=True)
    payload_hash = models.CharField(max_length=64)
    dealer = models.CharField(max_length=60)
    buyer = models.CharField(max_length=60)
    brand = models.CharField(max_length=40)
    unit_type = models.CharField(max_length=20)
    price_cents = models.BigIntegerField()
    down_cents = models.BigIntegerField()
    income_cents = models.BigIntegerField()
    debt_cents = models.BigIntegerField()
    score = models.IntegerField()
    term = models.IntegerField()
    status = models.CharField(max_length=16)
    offers = models.JSONField()
    chosen = models.JSONField(null=True)
    decision_ms = models.FloatField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["status", "-id"], name="app_queue")]


class Stipulation(models.Model):
    application = models.ForeignKey(Application, models.CASCADE, related_name="stipulations")
    name = models.CharField(max_length=60)
    received = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]


class Funding(models.Model):
    # One-to-one: the database itself refuses a second funding for a deal.
    application = models.OneToOneField(Application, models.CASCADE, related_name="funding")
    amount_cents = models.BigIntegerField()
    funded_at = models.DateTimeField(auto_now_add=True)


class Event(models.Model):
    application = models.ForeignKey(Application, models.CASCADE, related_name="events")
    text = models.CharField(max_length=200)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
