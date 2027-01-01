"""The made-up paper: eight systems, what each calls, which tables each writes, and what each costs."""

from dataclasses import dataclass


@dataclass(frozen=True)
class System:
    name: str
    does: str
    calls: tuple[str, ...]
    writes: tuple[str, ...]
    risk: int  # made up: 1 readers can wait, 2 the paper loses work or money, 3 readers are locked out
    if_it_fails: str


SYSTEMS = {
    "site": System("News website", "the front page readers open", ("pictures", "editor", "ads", "signin"), (), 3,
                   "readers see no news"),
    "pictures": System("Picture store", "the photos on every page", (), (), 1, "pages lose their photos"),
    "signin": System("Reader sign-in", "lets a paying reader past the paywall", (), ("readers",), 3,
                     "paying readers are locked out"),
    "subscriptions": System("Subscriptions", "takes new paying readers", ("mail",), ("readers",), 3,
                            "no one can subscribe"),
    "ads": System("Advertising", "puts adverts on pages", ("pictures",), ("ad_views",), 2, "advert income stops"),
    "editor": System("Article editor", "where stories are written", ("pictures",), ("stories",), 2,
                     "the newsroom cannot publish"),
    "archive": System("Archive", "old issues", ("pictures",), (), 1, "old issues are unreachable"),
    "mail": System("Mail", "sends mail to staff and readers", (), ("sent_mail",), 1, "mail waits in a queue"),
}

TABLE_WORDS = {"readers": "reader table (the list of who has paid)", "stories": "story table", "ad_views": "advert log", "sent_mail": "mail log"}

HOURS = 730
PRICE_DATE = "2027-01-01"
PRICE_LIST = "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/{}/current/us-east-1/index.json"
PRICES = [
    {"what": "AWS Fargate, per vCPU-hour", "usd": 0.04048, "source": PRICE_LIST.format("AmazonECS")},
    {"what": "AWS Fargate, per GB of memory per hour", "usd": 0.004445, "source": PRICE_LIST.format("AmazonECS")},
    {"what": "RDS PostgreSQL db.t4g.micro, one zone, per hour", "usd": 0.016,
     "source": PRICE_LIST.format("AmazonRDS")},
    {"what": "RDS gp3 storage, per GB per month", "usd": 0.115, "source": PRICE_LIST.format("AmazonRDS")},
    {"what": "S3 Standard, per GB per month (first 50 TB)", "usd": 0.023, "source": PRICE_LIST.format("AmazonS3")},
    {"what": "Application Load Balancer, per hour", "usd": 0.0225, "source": PRICE_LIST.format("AWSELB")},
    {"what": "SES, per mail sent to one person", "usd": 0.0001, "source": PRICE_LIST.format("AmazonSES")},
]

_TASK = HOURS * (0.25 * 0.04048 + 0.5 * 0.004445)  # one Fargate task of 0.25 vCPU and 0.5 GB
_DATABASE = HOURS * 0.016 + 20 * 0.115

# Made up: the bought paper's monthly bill today, and the size of each system on AWS.
COSTS = {
    "site": (420, "2 small containers", 2 * _TASK),
    "pictures": (260, "1 container, 500 GB of files", _TASK + 500 * 0.023),
    "signin": (180, "1 container, shares a database", _TASK + _DATABASE / 2),
    "subscriptions": (310, "1 container, shares a database", _TASK + _DATABASE / 2),
    "ads": (240, "1 container, 1 database", _TASK + _DATABASE),
    "editor": (390, "1 container, 1 database", _TASK + _DATABASE),
    "archive": (150, "1 container, 2,000 GB of files", _TASK + 2000 * 0.023),
    "mail": (210, "50,000 mails sent", 50000 * 0.0001),
}
SHARED = (0, "1 load balancer for all", HOURS * 0.0225)


def costs() -> dict:
    rows = [
        {"id": key, "name": SYSTEMS[key].name, "today": today, "size": size, "aws": round(aws, 2)}
        for key, (today, size, aws) in COSTS.items()
    ]
    rows.append({"id": "shared", "name": "Shared", "today": SHARED[0], "size": SHARED[1], "aws": round(SHARED[2], 2)})
    return {"rows": rows, "prices": PRICES, "date": PRICE_DATE}
