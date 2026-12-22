from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("booking", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name="booking",
            name="status",
            field=models.CharField(default="booked", max_length=10),
        ),
        migrations.RemoveField(model_name="booking", name="promo_code"),
    ]
