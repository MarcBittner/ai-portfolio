"""The page company's stop list, written by hand from the company's design before any finder existed."""

import json
from pathlib import Path

ROWS = {
    "bookings": [
        ("mi:app-booking", "redis-avail", "its own sign-in is made anew and its right is deleted"),
        ("mi:app-bookingapi", "psql-bookings", "Microsoft sign-in to the database is switched off for the move"),
        ("mi:func-mail", "psql-bookings", "same database, own sign-in made anew"),
        ("app:refund-export", "psql-bookings", "a Payments program the moved database no longer knows"),
        ("app:report-loader", "psql-bookings", "a Reports program the moved database no longer knows"),
        ("app:backup", "psql-bookings", "a Staff tools program the moved database no longer knows"),
        ("app:check-in", "psql-bookings", "a Front desk program the moved database no longer knows"),
        ("repo:campsite/booking-web", "app-booking", "the release's right on the site is deleted"),
        ("repo:campsite/booking-service", "app-bookingapi", "the release's right on the service is deleted"),
        ("group:Campsite support", "app-booking", "people's rights are deleted with all others"),
    ],
    "payments": [
        ("mi:app-pay", "kv-pay", "the vault still trusts the old directory"),
        ("mi:func-refund", "kv-pay", "its own sign-in is made anew"),
        ("mi:func-cards", "sql-ledger", "its own sign-in is made anew"),
        ("app:booking-service", "kv-pay", "a Bookings program the moved vault no longer knows"),
        ("app:booking-service", "sql-ledger", "a Bookings program whose right is deleted"),
        ("app:gate-codes", "kv-pay", "a Front desk program the moved vault no longer knows"),
        ("app:report-loader", "sql-ledger", "a Reports program whose right is deleted"),
        ("repo:campsite/payment-service", "app-pay", "the release's right is deleted"),
        ("group:Finance", "sql-ledger", "people's rights are deleted"),
    ],
    "frontdesk": [
        ("cluster:aks-desk", "aks-desk", "a Kubernetes cluster cannot change directory"),
        ("mi:aks-desk", "stsitemaps", "the cluster's own sign-in is lost"),
        ("app:dashboard", "sql-desk", "a Reports program whose right is deleted"),
        ("app:chat-helper", "sql-desk", "a Staff tools program whose right is deleted"),
    ],
    "reports": [
        ("mi:func-night", "streports", "its own sign-in is made anew"),
        ("mi:app-dash", "streports", "its own sign-in is made anew"),
    ],
    "stafftools": [
        ("mi:func-backup", "stshared", "its own sign-in is made anew"),
        ("mi:app-wiki", "stshared", "its own sign-in is made anew"),
        ("app:mail-templates", "stshared", "a Bookings program the moved store no longer knows"),
        ("app:refund-export", "stshared", "a Payments program the moved store no longer knows"),
        ("app:report-loader", "stshared", "a Reports program the moved store no longer knows"),
        ("app:dashboard", "stshared", "a Reports program the moved store no longer knows"),
        ("app:invoice-export", "stshared", "the server nobody listed, seen in two logs only"),
    ],
}

out = [{"account": a, "who": w, "opens": t, "why": y} for a, rows in ROWS.items() for w, t, y in rows]
(Path(__file__).parent / "company" / "expected_stops.json").write_text(json.dumps(out, indent=1) + "\n")
