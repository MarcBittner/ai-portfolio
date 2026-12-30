"""Made-up applications, the same on every start."""
import random

from .models import Applicant, Event, Job

KINDS = ["speeding", "speeding", "speeding", "lane_violation", "preventable_crash", "serious_violation"]


def seed(n=60):
    rnd = random.Random(1230)
    Applicant.objects.all().delete()
    events, jobs = [], []
    for i in range(1, n + 1):
        years = rnd.choice([0, 1, 2, 2, 3, 4, 5, 6, 8, 10, 12, 15])
        a = Applicant.objects.create(
            ref=f"A-{i:03d}",
            licence_class="B" if rnd.random() < 0.12 else "A",
            years_licensed=years,
            failed_drug_test=rnd.random() < 0.05,
        )
        for _ in range(rnd.choice([0, 0, 0, 1, 1, 2, 3])):
            events.append(Event(applicant=a, kind=rnd.choice(KINDS), months_ago=rnd.randint(1, 72)))
        at = max(years, 1) * 12
        while at > 0:
            length = rnd.choice([4, 7, 11, 18, 26, 40])
            end = max(at - length, 0)
            jobs.append(Job(applicant=a, started_months_ago=at, ended_months_ago=end))
            at = end - rnd.choice([0, 0, 0, 1, 2, 5, 9])
    Event.objects.bulk_create(events)
    Job.objects.bulk_create(jobs)
