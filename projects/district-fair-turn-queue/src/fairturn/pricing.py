"""Fargate compute only, from AWS's public price list; database, cache and load balancer not counted."""

REGION = "US East (N. Virginia)"
SOURCE = "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/current/us-east-1/index.json"
PUBLISHED = "December 10, 2026"
READ = "December 31, 2026"
VCPU_HOUR = 0.04048
GB_HOUR = 0.004445
HOURS_A_MONTH = 730

# The same sizes as infra/variables.tf.
TASK_VCPU = 0.5
TASK_GB = 1
WEB_TASKS = 2
WORKER_TASKS = 2
# Made up: how long the busy days last, and how many workers are added then.
EXTRA_WORKERS = 4
PEAK_HOURS = 60

TASK_HOUR = TASK_VCPU * VCPU_HOUR + TASK_GB * GB_HOUR


def monthly_base():
    return (WEB_TASKS + WORKER_TASKS) * HOURS_A_MONTH * TASK_HOUR


def monthly_extra_workers():
    return EXTRA_WORKERS * PEAK_HOURS * TASK_HOUR


def summary():
    return {
        "region": REGION, "source": SOURCE, "published": PUBLISHED, "read": READ,
        "vcpu_hour": VCPU_HOUR, "gb_hour": GB_HOUR, "monthly_base": round(monthly_base(), 2),
        "tasks": (f"{WEB_TASKS} web and {WORKER_TASKS} worker tasks of {TASK_VCPU} vCPU and {TASK_GB} GB, "
                  f"{HOURS_A_MONTH} hours a month. Database, cache and load balancer are not counted."),
    }
