from labsgate.models import SKILLS, Bet, Hub, Review, Rules


def log(bet, kept, reworked, people=6, weeks=8, cost=1.0, prefix="u"):
    """kept + reworked cases, dealt evenly over the weeks and the people."""
    n = kept + reworked
    return [f"{i % weeks + 1},{bet},{prefix}{i % people},{'kept' if i * kept // n != (i + 1) * kept // n else 'reworked'},{cost}"
            for i in range(n)]


def csv(*parts):
    return "\n".join(["week,bet,person,result,cost_usd", *[r for p in parts for r in p]])


def bet(id="a", **over):
    d = {"id": id, "name": id.upper(), "function": "Quality", "stage": "labs", "hub": "east", "asks": "transfer",
         "bar": 75, "claimed": 90, "owner": "Head of quality", "value_per_case": 20, "cases_per_year": 10_000,
         "invoice": 0, "invited": 10, "squad_logins": [], "missing": [], "extension_used": False,
         "in_region_only": False, "squad": {}, "needs": {}}
    return Bet(**{**d, **over})


def people(agent=0, integration=0, validation=0, platform=0):
    return dict(zip(SKILLS, (agent, integration, validation, platform), strict=True))


def review(bets, rows, east=None, west=None, calls=None, **rules):
    return Review(bets=bets, log=csv(*rows), hubs=Hub(east=east or people(), west=west or people()),
                  rules=Rules(**rules), calls=calls or {})
