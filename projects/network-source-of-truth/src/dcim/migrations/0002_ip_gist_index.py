from django.db import migrations


class Migration(migrations.Migration):
    atomic = False
    dependencies = [("dcim", "0001_initial")]
    operations = [
        migrations.RunSQL(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS dcim_ip_gist ON dcim_ipaddress USING gist (address inet_ops)",
            "DROP INDEX CONCURRENTLY IF EXISTS dcim_ip_gist",
        )
    ]
