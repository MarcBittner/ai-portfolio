from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="ClassSession",
            fields=[
                ("id", models.AutoField(primary_key=True, serialize=False)),
                ("release", models.CharField(max_length=6)),
                ("title", models.CharField(max_length=60)),
                ("when", models.CharField(max_length=30)),
                ("coach", models.CharField(max_length=40)),
                ("capacity", models.PositiveSmallIntegerField()),
            ],
            options={"ordering": ["id"]},
        ),
        migrations.CreateModel(
            name="Booking",
            fields=[
                ("id", models.AutoField(primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=60)),
                ("email", models.CharField(max_length=120)),
                ("seats", models.PositiveSmallIntegerField(default=1)),
                ("promo_code", models.CharField(blank=True, default="", max_length=20)),
                (
                    "session",
                    models.ForeignKey(on_delete=models.CASCADE, related_name="bookings", to="booking.classsession"),
                ),
            ],
            options={"ordering": ["id"]},
        ),
    ]
