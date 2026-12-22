"""The pull requests, the service map and the settings each request can carry."""
from itertools import product

DEPENDS_ON = {"claims-intake": [], "dispute-api": [], "payer-letter-worker": ["dispute-api"]}

PULL_REQUESTS = {
    101: {"title": "Reject claims that are not eligible for dispute", "author": "intake team",
          "files": ["services/claims-intake/eligibility.py"], "check": "eligibility",
          "asks": {"public_access": False, "data_mode": "synthetic", "ttl_hours": 72, "max_instances": 2}},
    102: {"title": "Compute the IDR filing deadline in the dispute API", "author": "disputes team",
          "files": ["services/dispute-api/deadlines.py"], "check": "deadline",
          "asks": {"public_access": True, "data_mode": "synthetic", "ttl_hours": 72, "max_instances": 2}},
    103: {"title": "Draft payer letters from real claim history", "author": "letters team",
          "files": ["services/payer-letter-worker/letter.py"], "check": "letter",
          "asks": {"public_access": False, "data_mode": "production_copy", "ttl_hours": 0, "max_instances": 2}},
}

CHOICES = {"public_access": [False, True], "data_mode": ["synthetic", "production_copy"],
           "ttl_hours": [72, 0], "max_instances": [2, 20]}


def services_for(number: int) -> list[str]:
    """Changed services plus what they call, so a preview holds nothing else."""
    changed = [f.split("/")[1] for f in PULL_REQUESTS[number]["files"]]
    needed = list(changed)
    for name in changed:
        needed += [d for d in DEPENDS_ON[name] if d not in needed]
    return sorted(needed)


def plan_key(number: int, settings: dict) -> str:
    return "pr{}-{}-{}-ttl{}-max{}".format(
        number, "public" if settings["public_access"] else "private", settings["data_mode"],
        settings["ttl_hours"], settings["max_instances"])


def tfvars(number: int, settings: dict) -> dict:
    return {"env_name": f"pr-{number}", "services": services_for(number), "image_tag": f"pr-{number}", **settings}


def every_request():
    for number in PULL_REQUESTS:
        for values in product(*CHOICES.values()):
            yield number, dict(zip(CHOICES, values))
