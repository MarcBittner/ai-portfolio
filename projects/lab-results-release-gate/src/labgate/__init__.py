import os

# Dagster reports usage by default; this app sends nothing out.
os.environ.setdefault("DAGSTER_DISABLE_TELEMETRY", "1")
