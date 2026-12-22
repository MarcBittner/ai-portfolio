from django.db import models

from .fields import CidrField


class Site(models.Model):
    name = models.CharField(max_length=60, unique=True)


class Rack(models.Model):
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="racks")
    name = models.CharField(max_length=40)
    u_height = models.PositiveSmallIntegerField(default=42)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["site", "name"], name="rack_name_per_site")]


class DeviceType(models.Model):
    vendor = models.CharField(max_length=40)
    model = models.CharField(max_length=60, unique=True)
    u_size = models.PositiveSmallIntegerField(default=1)


class Device(models.Model):
    name = models.CharField(max_length=80, unique=True)
    rack = models.ForeignKey(Rack, on_delete=models.CASCADE, related_name="devices")
    device_type = models.ForeignKey(DeviceType, on_delete=models.PROTECT)
    position = models.PositiveSmallIntegerField(help_text="lowest rack unit occupied")
    role = models.CharField(max_length=30)


class Interface(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="interfaces")
    name = models.CharField(max_length=40)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["device", "name"], name="interface_name_per_device")]


class Cable(models.Model):
    a = models.OneToOneField(Interface, on_delete=models.CASCADE, related_name="cable_a")
    b = models.OneToOneField(Interface, on_delete=models.CASCADE, related_name="cable_b")


class Prefix(models.Model):
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="prefixes")
    cidr = CidrField(unique=True)


class IPAddress(models.Model):
    address = models.GenericIPAddressField(unique=True)
    interface = models.ForeignKey(Interface, null=True, blank=True, on_delete=models.SET_NULL, related_name="addresses")
    dns_name = models.CharField(max_length=120, blank=True)


class ChangeLog(models.Model):
    at = models.DateTimeField(auto_now_add=True)
    object_type = models.CharField(max_length=40)
    object_id = models.BigIntegerField()
    action = models.CharField(max_length=20)
    before = models.JSONField(null=True)
    after = models.JSONField(null=True)


class WebhookDelivery(models.Model):
    at = models.DateTimeField(auto_now_add=True)
    change = models.ForeignKey(ChangeLog, on_delete=models.CASCADE, related_name="deliveries")
    status = models.CharField(max_length=20, default="queued")
    attempts = models.PositiveSmallIntegerField(default=0)
    response_code = models.PositiveSmallIntegerField(null=True)
    signature = models.CharField(max_length=80, blank=True)


class Report(models.Model):
    queued_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=20, default="queued")
    progress = models.PositiveSmallIntegerField(default=0)
    result = models.JSONField(null=True)
