import uuid

from django.db import models


class Night(models.Model):
    """One visitor's delivery night. Every write locks this row first."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    seen_at = models.DateTimeField(auto_now=True, db_index=True)
    clock = models.PositiveSmallIntegerField()  # simulated, minutes after midnight
    leaves = models.PositiveSmallIntegerField()
    ends = models.PositiveSmallIntegerField()
    hub_lat = models.FloatField()
    hub_lon = models.FloatField()
    applied = models.CharField(max_length=10, blank=True)


class Partner(models.Model):
    night = models.ForeignKey(Night, models.CASCADE, related_name="partners")
    name = models.CharField(max_length=40)
    promised = models.PositiveSmallIntegerField()
    ready = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["night", "name"], name="partner_once_a_night")]


class Order(models.Model):
    night = models.ForeignKey(Night, models.CASCADE, related_name="orders")
    code = models.CharField(max_length=12)
    customer = models.CharField(max_length=40)
    lat = models.FloatField()
    lon = models.FloatField()
    start = models.PositiveSmallIntegerField()
    end = models.PositiveSmallIntegerField()
    van = models.CharField(max_length=20)
    part_ok = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)  # goes up with each change the customer makes
    evening = models.CharField(max_length=10, default="tonight")  # tonight or tomorrow
    moved_by = models.CharField(max_length=10, blank=True)  # customer or dispatch
    delivered_at = models.PositiveSmallIntegerField(null=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["night", "code"], name="order_once_a_night")]


class Bag(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="bags")
    what = models.CharField(max_length=30)
    partner = models.ForeignKey(Partner, models.CASCADE, related_name="bags")
    place = models.CharField(max_length=10, default="partner")  # partner, van or customer

    class Meta:
        ordering = ["id"]


class RoutePlan(models.Model):
    """The options worked out at one moment, with the state they were worked out from."""
    night = models.ForeignKey(Night, models.CASCADE, related_name="plans")
    number = models.PositiveIntegerField()
    made_at = models.PositiveSmallIntegerField()
    options = models.JSONField()
    best = models.CharField(max_length=10)
    seen = models.JSONField()  # order versions and partner times

    class Meta:
        constraints = [models.UniqueConstraint(fields=["night", "number"], name="plan_number_once")]


class RouteStep(models.Model):
    night = models.ForeignKey(Night, models.CASCADE, related_name="steps")
    van = models.CharField(max_length=20)
    position = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=5)  # load or stop
    order = models.ForeignKey(Order, models.CASCADE, null=True)
    at = models.PositiveSmallIntegerField()
    part = models.BooleanField(default=False)
    state = models.CharField(max_length=10, default="open")  # open, done or skipped

    class Meta:
        ordering = ["van", "position"]
        constraints = [models.UniqueConstraint(fields=["night", "van", "position"], name="step_once")]


class Scan(models.Model):
    """The phone makes the id, so a scan that is sent twice is stored once."""
    id = models.UUIDField(primary_key=True)
    night = models.ForeignKey(Night, models.CASCADE, related_name="scans")
    van = models.CharField(max_length=20)
    position = models.PositiveSmallIntegerField()
    taken_at = models.PositiveSmallIntegerField()


class Entry(models.Model):
    night = models.ForeignKey(Night, models.CASCADE, related_name="log")
    at = models.PositiveSmallIntegerField()
    who = models.CharField(max_length=20)
    text = models.TextField()

    class Meta:
        ordering = ["id"]
