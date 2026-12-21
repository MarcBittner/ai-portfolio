from django.db import models


class Plan(models.Model):
    code = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=60)
    rate_mills = models.PositiveIntegerField(help_text="tenths of a cent per kWh")
    base_fee_cents = models.PositiveIntegerField()


class Customer(models.Model):
    account_no = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=80)


class PlanAssignment(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="assignments")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    start = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["customer", "start"], name="one_plan_per_start")]


class MeterRead(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="reads")
    day = models.DateField()
    wh = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["customer", "day"], name="one_read_per_day")]


class BillingRun(models.Model):
    period = models.CharField(max_length=7)
    created = models.DateTimeField(auto_now_add=True)
    invoices_created = models.PositiveIntegerField(default=0)
    invoices_skipped = models.PositiveIntegerField(default=0)
    failures = models.JSONField(default=list)


class Invoice(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="invoices")
    period = models.CharField(max_length=7)
    run = models.ForeignKey(BillingRun, on_delete=models.PROTECT)
    total_cents = models.IntegerField()
    estimated_days = models.JSONField(default=list)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["customer", "period"], name="one_invoice_per_period")]


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    kind = models.CharField(max_length=16)
    description = models.CharField(max_length=160)
    amount_cents = models.IntegerField()
    plan_code = models.CharField(max_length=16)

    class Meta:
        ordering = ["id"]


class Payment(models.Model):
    event_id = models.CharField(max_length=64, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="payments")
    amount_cents = models.PositiveIntegerField()
    received = models.DateTimeField(auto_now_add=True)
