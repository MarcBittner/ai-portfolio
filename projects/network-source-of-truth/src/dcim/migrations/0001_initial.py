import django.db.models.deletion
from django.db import migrations, models

import dcim.fields


def pk():
    return ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"))


def fk(to, related, **kw):
    kw.setdefault("on_delete", django.db.models.deletion.CASCADE)
    return models.ForeignKey(to=to, related_name=related, **kw)


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel("Site", [pk(), ("name", models.CharField(max_length=60, unique=True))]),
        migrations.CreateModel(
            "Rack",
            [pk(), ("name", models.CharField(max_length=40)), ("u_height", models.PositiveSmallIntegerField(default=42)),
             ("site", fk("dcim.site", "racks"))],
        ),
        migrations.AddConstraint("rack", models.UniqueConstraint(fields=["site", "name"], name="rack_name_per_site")),
        migrations.CreateModel(
            "DeviceType",
            [pk(), ("vendor", models.CharField(max_length=40)), ("model", models.CharField(max_length=60, unique=True)),
             ("u_size", models.PositiveSmallIntegerField(default=1))],
        ),
        migrations.CreateModel(
            "Device",
            [pk(), ("name", models.CharField(max_length=80, unique=True)),
             ("position", models.PositiveSmallIntegerField(help_text="lowest rack unit occupied")),
             ("role", models.CharField(max_length=30)),
             ("rack", fk("dcim.rack", "devices")),
             ("device_type", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="dcim.devicetype"))],
        ),
        migrations.CreateModel("Interface", [pk(), ("name", models.CharField(max_length=40)), ("device", fk("dcim.device", "interfaces"))]),
        migrations.AddConstraint("interface", models.UniqueConstraint(fields=["device", "name"], name="interface_name_per_device")),
        migrations.CreateModel(
            "Cable",
            [pk(),
             ("a", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="cable_a", to="dcim.interface")),
             ("b", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="cable_b", to="dcim.interface"))],
        ),
        migrations.CreateModel("Prefix", [pk(), ("cidr", dcim.fields.CidrField(unique=True)), ("site", fk("dcim.site", "prefixes"))]),
        migrations.CreateModel(
            "IPAddress",
            [pk(), ("address", models.GenericIPAddressField(unique=True)), ("dns_name", models.CharField(blank=True, max_length=120)),
             ("interface", fk("dcim.interface", "addresses", null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL))],
        ),
        migrations.CreateModel(
            "ChangeLog",
            [pk(), ("at", models.DateTimeField(auto_now_add=True)), ("object_type", models.CharField(max_length=40)),
             ("object_id", models.BigIntegerField()), ("action", models.CharField(max_length=20)),
             ("before", models.JSONField(null=True)), ("after", models.JSONField(null=True))],
        ),
        migrations.CreateModel(
            "WebhookDelivery",
            [pk(), ("at", models.DateTimeField(auto_now_add=True)), ("status", models.CharField(default="queued", max_length=20)),
             ("attempts", models.PositiveSmallIntegerField(default=0)), ("response_code", models.PositiveSmallIntegerField(null=True)),
             ("signature", models.CharField(blank=True, max_length=80)), ("change", fk("dcim.changelog", "deliveries"))],
        ),
        migrations.CreateModel(
            "Report",
            [pk(), ("queued_at", models.DateTimeField(auto_now_add=True)), ("started_at", models.DateTimeField(null=True)),
             ("finished_at", models.DateTimeField(null=True)), ("status", models.CharField(default="queued", max_length=20)),
             ("progress", models.PositiveSmallIntegerField(default=0)), ("result", models.JSONField(null=True))],
        ),
    ]
