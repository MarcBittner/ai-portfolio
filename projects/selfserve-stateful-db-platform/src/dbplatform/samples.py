SAMPLES = [
    {"id": "prod", "name": "1. Production analytics",
     "text": "Team checkout needs a production cluster on AWS in the EU: 2 shards, 3 replicas, 64 GB RAM, 2 TB of storage, around 900 queries per second, keep 90 days."},
    {"id": "risky", "name": "2. A risky ask",
     "text": "We're the growth team. Spin up a customer-facing database on GCP, single copy is fine, 3000 qps, and make it reachable from anywhere so our laptop scripts work."},
    {"id": "vague", "name": "3. A vague ask",
     "text": "Hey, the ml-features folks want somewhere to dump events from their experiment. Europe please, nothing fancy."},
]

# (request, fields a careful platform engineer would read from it); written by hand, including phrasings the rules do not cover.
EVAL_CASES = [
    ("Team search wants a production cluster on GCP, 3 shards, 3 replicas, 128 GB of RAM.",
     {"team": "search", "cloud": "gcp", "env": "prod", "shards": 3, "replicas": 3, "memory_gb": 128}),
    ("Staging box on Azure for the billing team, two copies, 500 GB of disk.",
     {"team": "billing", "cloud": "azure", "env": "staging", "replicas": 2, "disk_gb": 500}),
    ("A dev sandbox in Singapore, 14 days retention.", {"env": "dev", "area": "ap", "retention_days": 14}),
    ("Customer-facing, must be private, 5k qps, AWS us.", {"env": "prod", "exposure": "private", "peak_qps": 5000, "cloud": "aws", "area": "us"}),
    ("Please make it internet-facing in Frankfurt.", {"exposure": "public", "area": "eu"}),
    ("Four shards and triple redundancy for live traffic in Dublin.", {"shards": 4, "replicas": 3, "env": "prod", "area": "eu"}),
    ("Roughly two thousand queries a second, hold a quarter of data.", {"peak_qps": 2000, "retention_days": 90}),
    ("Give us a cluster to play with.", {"env": "dev"}),
    ("The payments squad needs a prod database with 4 TB of data.", {"team": "payments", "env": "prod", "disk_gb": 4000}),
    ("Do not expose it publicly; staging in US, 64gb memory.", {"exposure": "private", "env": "staging", "area": "us", "memory_gb": 64}),
]
EVAL_FLOOR = 0.7
