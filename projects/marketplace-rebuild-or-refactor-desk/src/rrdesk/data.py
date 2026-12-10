"""A made-up wholesale marketplace: licensed brands sell to licensed retailers in many markets."""

# cfr: change failure rate %. lead: days from commit to production. inc: incidents last quarter.
# cloud: $k per month. save: share of that bill the work removes. refactor/rebuild: engineer-quarters.
AREAS = [
    {"id": "orders", "name": "Wholesale ordering", "stack": "Python monolith", "cfr": 24, "lead": 11, "inc": 7,
     "cloud": 96, "save": 0.20, "refactor": 10, "rebuild": 22,
     "soc2": [],
     "notes": [
         "The data model assumes one order has one seller and one market. Split shipments and multi-state orders cannot be represented without duplicating the order.",
         "Releases wait for a full regression run because order code and invoicing code import each other.",
     ]},
    {"id": "payments", "name": "Invoicing and payments", "stack": "Python service, Postgres", "cfr": 19, "lead": 8, "inc": 4,
     "cloud": 41, "save": 0.10, "refactor": 6, "rebuild": 16,
     "soc2": ["Production database access is shared and not reviewed quarterly"],
     "notes": [
         "Retry logic is copied in five places and two of them can post the same payment twice.",
         "Month end needs an engineer to rerun the reconciliation job by hand.",
     ]},
    {"id": "compliance", "name": "State track-and-trace connectors", "stack": "Cron scripts per market", "cfr": 31, "lead": 6, "inc": 11,
     "cloud": 18, "save": 0.15, "refactor": 7, "rebuild": 9,
     "soc2": ["Connector credentials live in environment files with no rotation"],
     "notes": [
         "Each market is a separate script. Adding a market means copying one, and the design has no way to replay a failed day.",
         "On call restarts a stuck sync most weekends.",
     ]},
    {"id": "catalog", "name": "Catalog and search", "stack": "Python, Elasticsearch", "cfr": 9, "lead": 3, "inc": 2,
     "cloud": 63, "save": 0.30, "refactor": 4, "rebuild": 14,
     "soc2": [],
     "notes": [
         "I would love to rewrite this in Go. Python feels dated.",
         "The search cluster is sized for a peak we have not seen in a year.",
     ]},
    {"id": "mobile", "name": "Retailer mobile app", "stack": "React Native", "cfr": 22, "lead": 16, "inc": 3,
     "cloud": 7, "save": 0.0, "refactor": 5, "rebuild": 12,
     "soc2": [],
     "notes": [
         "Releases are manual and one person holds the signing keys.",
         "The screens are tangled: a small change to the cart breaks the order history view.",
     ]},
    {"id": "data", "name": "Brand analytics", "stack": "Warehouse plus nightly jobs", "cfr": 8, "lead": 4, "inc": 1,
     "cloud": 52, "save": 0.25, "refactor": 3, "rebuild": 10,
     "soc2": ["Customer exports are not logged"],
     "notes": [
         "Some reports are slow, but customers have not complained.",
         "We should probably move to a newer warehouse because everyone else has.",
     ]},
]
BY_ID = {a["id"]: a for a in AREAS}

ENGINEERS = 36
PLATFORM_SHARE = 0.25
LOADED_COST_K = 230
AUDIT_QUARTER = 2
SOC2_FIX_EQ = 1.5
