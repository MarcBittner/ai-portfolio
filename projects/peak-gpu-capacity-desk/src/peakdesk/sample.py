"""Invented services, GPU pool, jobs and prices."""
from .schema import Job, Pool

SERVICES_CSV = """name,owner,peak_rps,service_ms,slots,gpus_per_replica,p99_target_ms,priority,fallback_ms
Ad click ranking,Ads,120000,8,8,1,60,1,5
Feed retrieval,Content,45000,12,8,1,90,1,0
Friend suggestions,Growth,20000,10,8,1,80,2,7
Chat assistant,Assistant,260,1800,16,2,12000,2,900
Image captions,Content,1100,120,8,1,800,3,70
"""

POOLS = [
    Pool(gpu="H100", cloud="Cloud A", count=340, hourly_usd=4.0, speed=1.0),
    Pool(gpu="A100", cloud="Cloud A", count=120, hourly_usd=2.6, speed=0.7),
    Pool(gpu="L40S", cloud="Cloud B", count=160, hourly_usd=1.9, speed=0.55),
]

JOBS = [
    Job(name="Nightly ranker retrain", gpu="H100", gpus=80, can_pause=True),
    Job(name="LLM post-training run", gpu="H100", gpus=48, can_pause=False),
    Job(name="Embedding backfill", gpu="A100", gpus=48, can_pause=True),
]
