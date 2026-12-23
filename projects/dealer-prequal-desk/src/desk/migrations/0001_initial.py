
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Program',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=80)),
                ('brand', models.CharField(blank=True, max_length=40)),
                ('unit_types', models.JSONField()),
                ('min_score', models.IntegerField()),
                ('max_advance_pct', models.IntegerField()),
                ('max_payment_pct', models.IntegerField()),
                ('apr', models.DecimalField(decimal_places=2, max_digits=5)),
                ('max_term', models.IntegerField()),
            ],
        ),
        migrations.CreateModel(
            name='Application',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key', models.CharField(max_length=64, unique=True)),
                ('payload_hash', models.CharField(max_length=64)),
                ('dealer', models.CharField(max_length=60)),
                ('buyer', models.CharField(max_length=60)),
                ('brand', models.CharField(max_length=40)),
                ('unit_type', models.CharField(max_length=20)),
                ('price_cents', models.BigIntegerField()),
                ('down_cents', models.BigIntegerField()),
                ('income_cents', models.BigIntegerField()),
                ('debt_cents', models.BigIntegerField()),
                ('score', models.IntegerField()),
                ('term', models.IntegerField()),
                ('status', models.CharField(max_length=16)),
                ('offers', models.JSONField()),
                ('chosen', models.JSONField(null=True)),
                ('decision_ms', models.FloatField(default=0)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'indexes': [models.Index(fields=['status', '-id'], name='app_queue')],
            },
        ),
        migrations.CreateModel(
            name='Event',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('text', models.CharField(max_length=200)),
                ('at', models.DateTimeField(auto_now_add=True)),
                ('application', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='events', to='desk.application')),
            ],
            options={
                'ordering': ['id'],
            },
        ),
        migrations.CreateModel(
            name='Funding',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('amount_cents', models.BigIntegerField()),
                ('funded_at', models.DateTimeField(auto_now_add=True)),
                ('application', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='funding', to='desk.application')),
            ],
        ),
        migrations.CreateModel(
            name='Stipulation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=60)),
                ('received', models.BooleanField(default=False)),
                ('application', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='stipulations', to='desk.application')),
            ],
            options={
                'ordering': ['id'],
            },
        ),
    ]
