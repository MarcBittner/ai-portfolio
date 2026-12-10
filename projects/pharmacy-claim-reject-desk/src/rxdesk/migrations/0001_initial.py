import django.db.models.deletion
from django.db import migrations, models

ID = ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"))


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Pharmacy",
            fields=[ID, ("slug", models.SlugField(unique=True)), ("name", models.CharField(max_length=80))],
        ),
        migrations.CreateModel(
            name="Claim",
            fields=[
                ID,
                ("ref", models.CharField(max_length=16)),
                ("patient", models.CharField(max_length=60)),
                ("drug", models.CharField(max_length=60)),
                ("plan", models.CharField(max_length=60)),
                ("reject_code", models.CharField(max_length=4)),
                ("facts", models.JSONField(default=dict)),
                ("status", models.CharField(default="open", max_length=12)),
                ("outcome", models.CharField(blank=True, max_length=300)),
                ("pharmacy", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                               related_name="claims", to="rxdesk.pharmacy")),
            ],
            options={
                "ordering": ["ref"],
                "constraints": [models.UniqueConstraint(fields=("pharmacy", "ref"), name="ref_unique_per_pharmacy")],
            },
        ),
        migrations.CreateModel(
            name="AuditEvent",
            fields=[
                ID,
                ("actor", models.CharField(max_length=40)),
                ("action", models.CharField(max_length=40)),
                ("detail", models.TextField(blank=True)),
                ("at", models.DateTimeField(auto_now_add=True)),
                ("claim", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                            related_name="events", to="rxdesk.claim")),
            ],
            options={"ordering": ["id"]},
        ),
    ]
