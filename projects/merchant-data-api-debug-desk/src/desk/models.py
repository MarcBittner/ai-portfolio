from django.db import models


class Merchant(models.Model):
    name = models.CharField(max_length=60)

    class Meta:
        app_label = "desk"


class Transaction(models.Model):
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, db_index=False)
    ts = models.DateTimeField()
    amount_cents = models.IntegerField()
    card_brand = models.CharField(max_length=12)
    status = models.CharField(max_length=10)

    class Meta:
        app_label = "desk"
