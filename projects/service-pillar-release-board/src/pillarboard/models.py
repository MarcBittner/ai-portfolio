from django.db import models


class Pro(models.Model):
    name = models.CharField(max_length=60)
    zip3 = models.CharField(max_length=3)
    rating = models.DecimalField(max_digits=3, decimal_places=2)


class Slot(models.Model):
    pro = models.ForeignKey(Pro, on_delete=models.CASCADE, related_name="slots")
    hour = models.PositiveSmallIntegerField()
    taken = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["pro", "hour"], name="one_slot_per_pro_hour")]


class Booking(models.Model):
    customer = models.CharField(max_length=60)
    zip3 = models.CharField(max_length=3)
    hour = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=12)
    pro = models.ForeignKey(Pro, null=True, on_delete=models.SET_NULL)
    idem_key = models.CharField(max_length=64, unique=True)
    why = models.CharField(max_length=200, default="")


class Payment(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE)
    amount_cents = models.PositiveIntegerField()
    state = models.CharField(max_length=12)


class Message(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    to = models.CharField(max_length=60)
    body = models.CharField(max_length=200)


class Pillar(models.Model):
    name = models.CharField(max_length=40, unique=True)
    tests_pass = models.BooleanField()
    coverage = models.PositiveSmallIntegerField()
    critical_vulns = models.PositiveSmallIntegerField()
    flaky_pct = models.DecimalField(max_digits=4, decimal_places=1)
    image_scanned = models.BooleanField()
    migration_reversible = models.BooleanField()


class WorkItem(models.Model):
    title = models.CharField(max_length=100)
    pillar = models.CharField(max_length=40)
    stage = models.CharField(max_length=12)
    days_in_stage = models.PositiveSmallIntegerField()
    waiting_on = models.CharField(max_length=40, default="")
