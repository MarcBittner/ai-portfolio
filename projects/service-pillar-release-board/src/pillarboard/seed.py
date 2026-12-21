import os

import django


def run(force=False):
    from .models import Booking, Message, Payment, Pillar, Pro, Slot, WorkItem

    if Pro.objects.exists() and not force:
        return
    for m in (Message, Payment, Booking, Slot, Pro, Pillar, WorkItem):
        m.objects.all().delete()
    pros = [("Ana", "900", "4.90"), ("Bea", "900", "4.60"), ("Cy", "902", "4.80"), ("Dee", "910", "4.95")]
    for name, z, r in pros:
        p = Pro.objects.create(name=name, zip3=z, rating=r)
        for h in (9, 10, 11, 13, 14):
            Slot.objects.create(pro=p, hour=h)
    pillars = [
        ("matching", True, 91, 0, "0.8", True, True),
        ("scheduling", True, 86, 0, "1.4", True, True),
        ("payments", True, 78, 1, "0.5", False, True),
        ("comms", False, 83, 0, "4.2", True, True),
        ("compliance", True, 88, 0, "0.9", True, False),
    ]
    for n, t, c, v, f, i, m in pillars:
        Pillar.objects.create(name=n, tests_pass=t, coverage=c, critical_vulns=v, flaky_pct=f, image_scanned=i, migration_reversible=m)
    work = [
        ("Retry failed card captures", "payments", "review", 6, "security review"),
        ("Rebuild crew-availability index", "matching", "review", 5, "security review"),
        ("Rate-limit message sends", "comms", "review", 4, "security review"),
        ("Holiday scheduling rules", "scheduling", "doing", 2, ""),
        ("Swap SMS provider client", "comms", "doing", 1, ""),
        ("Backfill refund ledger", "payments", "doing", 3, ""),
        ("Pin base image digests", "compliance", "release", 1, "release window"),
        ("Add pro background-check expiry job", "compliance", "todo", 0, ""),
        ("Idempotency keys on payouts", "payments", "todo", 0, ""),
        ("Match score explain page", "matching", "done", 0, ""),
    ]
    for t, p, s, d, w in work:
        WorkItem.objects.create(title=t, pillar=p, stage=s, days_in_stage=d, waiting_on=w)


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pillarboard.settings")
    django.setup()
    run()
