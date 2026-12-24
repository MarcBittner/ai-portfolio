"""Invented merge requests, as a principal engineer would find them on a Monday."""

from .settings import DEFAULTS

CHANGES = [
    {"id": "41", "title": "Direct sync so reporting gets data sooner", "author": "Priya, junior engineer",
     "note": "The reporting team waits on the transfer queue. I peered the two VPCs and opened Postgres so they can read straight through.",
     "set": {"reporting_sync": True}},
    {"id": "42", "title": "Trim the monthly bill", "author": "Tom, mid-level engineer",
     "note": "One guard task is enough for our volume, and the standby database and long backups cost money we do not need to spend.",
     "set": {"guard_copies": 1, "db_standby": False, "backup_days": 1}},
    {"id": "43", "title": "Fix: guard cannot read the new bucket", "author": "Sam, junior engineer",
     "note": "Permission denied in the test run. Gave the guard full S3 and SQS and pointed it at the latest image to pick up the fix.",
     "set": {"broad_access": True, "image_pinned": False}},
    {"id": "44", "title": "Keep 30 days of restore points", "author": "Aisha, mid-level engineer",
     "note": "The last restore rehearsal showed two weeks is tight for our review cycle.",
     "set": {"backup_days": 30}},
]


def settings_for(change: dict) -> dict:
    return {**DEFAULTS, **change["set"]}
