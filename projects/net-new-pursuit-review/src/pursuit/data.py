"""Invented pursuits. No account here has ever bought from us."""

LETTERS = {
    "metrics": "Metrics",
    "buyer": "Economic buyer",
    "criteria": "Decision criteria",
    "process": "Decision process",
    "paper": "Paper process",
    "pain": "Pain",
    "champion": "Champion",
    "competition": "Competition",
}

SES = ["Priya", "Devon", "Luis"]


def _deal(key, account, se, incumbent, value, rep_call, evidence, poc_criteria=(), poc_weeks=None, tb=500):
    return {
        "key": key, "account": account, "se": se, "incumbent": incumbent, "value": value, "rep_call": rep_call,
        "evidence": {k: ({"score": evidence[k][0], "note": evidence[k][1]} if k in evidence else
                         {"score": 0, "note": ""}) for k in LETTERS},
        "criteria": [dict(zip(("test", "target", "agreed"), c)) for c in poc_criteria],
        "poc_weeks": poc_weeks, "poc_started": False, "tb": tb,
    }


def seed() -> list[dict]:
    return [
        _deal("harbor", "Harborline Bank", "Priya", "Legacy disk array", 2_400_000, "Commit", {
            "metrics": (2, "Overnight settlement run must finish before 05:00; it ends at 06:40 today."),
            "buyer": (2, "CIO signs above $1M and attended the second meeting."),
            "criteria": (2, "Latency under load, no downtime during upgrades, five year cost."),
            "process": (1, "Architecture board, then procurement. No date yet."),
            "pain": (2, "Missed settlement cut-off four times this quarter."),
            "champion": (2, "Director of infrastructure has booked two internal reviews for us."),
            "competition": (1, "Incumbent offering a discounted renewal."),
        }, [("Settlement batch run time", "under 4 hours", True),
            ("Upgrade with no outage", "zero failed transactions", True)], 4, 900),
        _deal("northwind", "Northgate Retail", "Devon", "Legacy hybrid array", 1_800_000, "Commit", {
            "criteria": (1, "Asked for a price per terabyte."),
            "pain": (1, "Says reporting is slow. No number given."),
            "champion": (1, "Storage admin likes the demo; no access to leadership."),
            "competition": (1, "Renewal quote already received."),
        }, [("Performance feels faster", "", False)], None, 600),
        _deal("calder", "Calder Health System", "Luis", "Legacy all-flash array", 3_100_000, "Best case", {
            "metrics": (2, "Image retrieval under 2 seconds for radiologists."),
            "buyer": (1, "CFO named as signer; not yet met."),
            "criteria": (2, "Retrieval time, ransomware recovery time, migration with no downtime."),
            "process": (2, "Clinical IT committee on the second Tuesday; budget closes in June."),
            "paper": (1, "Security review takes six weeks."),
            "pain": (2, "A restore test took 31 hours."),
            "champion": (2, "VP of clinical systems presented our design to the committee."),
            "competition": (1, "Incumbent is proposing an expansion shelf."),
        }, [("Full restore of the imaging store", "under 4 hours", True)], 5, 1400),
        _deal("tessel", "Tessel Motors", "Priya", "Legacy file storage", 1_200_000, "Best case", {
            "metrics": (1, "Simulation jobs queue behind storage."),
            "pain": (2, "Engineers wait half a day for crash simulation results."),
            "criteria": (1, "Wants shorter queues; no measure agreed."),
            "process": (1, "Engineering IT decides, then purchasing."),
            "champion": (1, "Simulation lead is interested."),
            "competition": (1, "Also evaluating a public cloud file service."),
        }, [], None, 400),
        _deal("orchard", "Orchard Mutual", "Devon", "Legacy disk array", 750_000, "Pipeline", {
            "criteria": (1, "Sent a generic feature checklist."),
        }, [], None, 250),
        _deal("vantage", "Vantage Freight", "Luis", "Legacy hybrid array", 1_500_000, "Commit", {
            "metrics": (2, "Kubernetes volumes must attach in under 30 seconds after a node fails."),
            "buyer": (2, "CTO owns the platform budget and asked for the test plan."),
            "criteria": (2, "Failover time, snapshot recovery, cost over five years."),
            "process": (2, "Test in May, board vote in June."),
            "paper": (2, "Master agreement already redlined by legal."),
            "pain": (2, "A node failure stopped shipment tracking for 50 minutes."),
            "champion": (2, "Head of platform engineering runs the evaluation."),
            "competition": (2, "Incumbent has no container storage answer on file."),
        }, [("Volume reattach after node loss", "under 30 seconds", True),
            ("Snapshot restore of tracking database", "under 10 minutes", True)], 3, 700),
    ]
