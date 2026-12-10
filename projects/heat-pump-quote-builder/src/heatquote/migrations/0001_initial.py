import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Quote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("visitor", models.CharField(db_index=True, max_length=64)),
                ("customer", models.CharField(max_length=80)),
                ("facts", models.JSONField()),
                ("lines", models.JSONField()),
                ("total", models.IntegerField()),
                ("created", models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.CreateModel(
            name="Booking",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("visitor", models.CharField(max_length=64)),
                ("crew", models.CharField(max_length=20)),
                ("day", models.DateField()),
                ("quote", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="days", to="heatquote.quote")),
            ],
        ),
        migrations.AddConstraint(
            model_name="booking",
            constraint=models.UniqueConstraint(fields=("visitor", "crew", "day"), name="one_job_per_crew_per_day"),
        ),
    ]
