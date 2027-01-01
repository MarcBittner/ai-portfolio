"""Five findings about this system as it was: one line for everybody, no protection."""

from . import pricing
from .names import district
from .source import where
from .ways import CALLER, OTHER

UNMEASURED = "Not measured yet: choose \"{}\" and run the rush."
NO_CHANGE = "$0 a month in Fargate compute"


def money(value):
    return f"+${value:,.2f} a month in Fargate compute"


def findings(fair, one_line):
    """Ordered by what hurts families first. Each proof is a figure or a try from the visitor's runs."""
    latest = one_line or fair
    ways = (latest or {}).get("ways", [])
    reads = [w for w in ways[:6] if w["open_copy_got_through"]]
    leaks = [w for w in ways[6:] if w["open_copy_got_through"]]
    no_run = UNMEASURED.format("A fair turn for each district")

    return [
        {
            "title": "One district can read and write another's pupils.",
            "proof": (f"{len(reads)} of 6 tries got through on the copy without protection. A forgotten filter, "
                      f"run as {district(CALLER)}: {reads[2]['open_words']}." if len(reads) > 2 else no_run),
            "where": where("graph.py", "return models.Pupil.objects.filter(run_id="),
            "repair": ("Row security, forced, on every district table. The application owns none of them and "
                       "sets the district inside each transaction only."),
            "hours_estimate": 24,
            "monthly_change": NO_CHANGE,
        },
        {
            "title": "Families in other districts wait behind the biggest one.",
            "proof": (f"With one line they waited up to {one_line['others_longest_wait']} seconds; on a quiet "
                      f"day {one_line['quiet_longest_wait']} seconds." if one_line
                      else UNMEASURED.format("One line for everybody")),
            "where": where("queues.py", "return EVERYBODY"),
            "repair": "One Celery queue for each district, taken in turn, with a prefetch limit of 1.",
            "hours_estimate": 12,
            "monthly_change": NO_CHANGE,
        },
        {
            "title": "A message or a shared cache gives away that a pupil exists elsewhere.",
            "proof": (f"{len(leaks)} of 2 tries got through. {district(CALLER)} {leaks[-1]['open_words']} "
                      f"(the pupil is {district(OTHER)}'s)." if leaks else no_run),
            "where": where("schema.sql", "ADD CONSTRAINT pupil_number_taken UNIQUE (run_id, pupil_number)"),
            "repair": "Put the district into every unique key, foreign key and cache key.",
            "hours_estimate": 8,
            "monthly_change": NO_CHANGE,
        },
        {
            "title": "The number of workers stays the same while the line grows.",
            "proof": (f"Two workers were all there was until a job had waited "
                      f"{latest['third_worker']['oldest_wait_then']} seconds and "
                      f"{peak(latest)} jobs were in line." if latest and latest["third_worker"]["asked_at"]
                      else no_run),
            "where": where("supervisor.py", "BASE_WORKERS = 2"),
            "repair": (f"Add workers when the oldest job waits too long: up to {pricing.EXTRA_WORKERS} more, "
                       f"for {pricing.PEAK_HOURS} busy hours a month (both made up)."),
            "hours_estimate": 10,
            "monthly_change": money(pricing.monthly_extra_workers()),
        },
        {
            "title": "One district can send as fast as it likes.",
            "proof": (f"In its busiest second {latest['big_name']} sent {latest['busiest_second']['big']} "
                      f"applications; no other district sent more than {latest['busiest_second']['other']}."
                      if latest else no_run),
            "where": where("views.py", "if not limits.take("),
            "repair": "A share for each district at the web door: over it, HTTP 429 with Retry-After.",
            "hours_estimate": 6,
            "monthly_change": NO_CHANGE,
        },
    ]


def peak(result):
    series = result["series"]
    return max(sum(column) for column in zip(series["big"], *series["others"], strict=True))


def markdown(fair, one_line):
    price = pricing.summary()
    about = ("All districts, families and pupils are made up. The findings describe this demo system as it was "
             "with one line for everybody and no protection. Hours are an estimate.")
    lines = ["# Audit of the made-up enrollment system", "", about, ""]
    for number, item in enumerate(findings(fair, one_line), 1):
        lines += [f"## {number}. {item['title']}", "", f"- Proof: {item['proof']}", f"- Where: `{item['where']}`",
                  f"- Repair: {item['repair']}", f"- Hours (estimate): {item['hours_estimate']}",
                  f"- AWS bill: {item['monthly_change']}", ""]
    rates = (f"Fargate prices for {price['region']}: ${price['vcpu_hour']} per vCPU-hour, ${price['gb_hour']} per "
             f"GB-hour. Price list published {price['published']}, read {price['read']}: {price['source']}")
    lines += ["## The bill", "", f"Before: ${price['monthly_base']:,.2f} a month. {price['tasks']}", rates, "", "The Terraform in infra/ was not put into an AWS account.", ""]
    return "\n".join(lines)
