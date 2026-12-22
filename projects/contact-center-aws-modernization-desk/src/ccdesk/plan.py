"""Sizes the target, prices it, writes the Terraform root and orders the migration."""
import math

from .estate import CLIENTS, FINDINGS, HOURS, PRICE_HOUR, PROFILES, SERVERS

NODE_TYPE, NODE_VCPU, NODE_HOUR = "m6i.large", 2, 0.096
TARGET_BUSY = 0.65
EBS_GB_MONTH, RDS_GB_MONTH = 0.08, 0.23
RDS_CLASS, RDS_MULTI_AZ_HOUR = "db.r6g.large", 0.45
CACHE_TYPE, CACHE_HOUR = "cache.r6g.large", 0.206
EKS_HOUR, NAT_HOUR = 0.10, 0.045


def today_cost() -> int:
    return round(sum(PRICE_HOUR[s["type"]] * HOURS + s["disk_gb"] * EBS_GB_MONTH for s in SERVERS))


def size_nodes(volume: float, az_count: int) -> dict:
    busy = sum(s["vcpu"] * s["peak_cpu"] / 100 for s in SERVERS if s["app"]) * volume
    nodes = max(az_count, math.ceil(busy / (NODE_VCPU * TARGET_BUSY)))
    return {"busy_vcpu": round(busy, 1), "nodes": nodes, "node_type": NODE_TYPE,
            "peak_busy_pct": round(100 * busy / (nodes * NODE_VCPU))}


def target_costs(nodes: int, az_count: int) -> list[dict]:
    rows = [
        ("EKS control plane", EKS_HOUR * HOURS),
        (f"{nodes} x {NODE_TYPE} nodes", nodes * NODE_HOUR * HOURS),
        (f"RDS PostgreSQL {RDS_CLASS}, two zones, 1,000 GB", RDS_MULTI_AZ_HOUR * HOURS + 1000 * RDS_GB_MONTH),
        (f"Redis, 2 x {CACHE_TYPE}", 2 * CACHE_HOUR * HOURS),
        (f"{az_count} NAT gateways", az_count * NAT_HOUR * HOURS),
    ]
    return [{"item": item, "monthly": round(cost)} for item, cost in rows]


def main_tf(client: str, nodes: int) -> str:
    c = CLIENTS[client]
    p = PROFILES[c["profile"]]
    name = f"cc-{c['slug']}"
    tags = f'{{ Client = "{c["slug"]}", Environment = "prod", Owner = "cloud-platform" }}'
    return f'''terraform {{
  required_version = ">= 1.7"
  required_providers {{
    aws = {{ source = "hashicorp/aws", version = "~> 5.0" }}
  }}
}}

provider "aws" {{
  region = "{c['region']}"
  default_tags {{
    tags = {tags}
  }}
}}

provider "aws" {{
  alias  = "dr"
  region = "{c['dr_region']}"
  default_tags {{
    tags = {tags}
  }}
}}

module "network" {{
  source             = "./modules/network"
  name               = "{name}"
  az_count           = {p['az_count']}
  log_retention_days = {p['log_days']}
}}

module "platform" {{
  source             = "./modules/platform"
  name               = "{name}"
  subnet_ids         = module.network.private_subnet_ids
  node_type          = "{NODE_TYPE}"
  node_count         = {nodes}
  log_retention_days = {p['log_days']}
}}

module "database" {{
  source                   = "./modules/database"
  providers                = {{ aws = aws, aws.dr = aws.dr }}
  name                     = "{name}-pg"
  vpc_id                   = module.network.vpc_id
  subnet_ids               = module.network.private_subnet_ids
  client_security_group_id = module.platform.cluster_security_group_id
  instance_class           = "{RDS_CLASS}"
  storage_gb               = 1000
  backup_days              = {p['backup_days']}
}}

module "session_cache" {{
  source                   = "./modules/session_cache"
  name                     = "{name}-sessions"
  vpc_id                   = module.network.vpc_id
  subnet_ids               = module.network.private_subnet_ids
  client_security_group_id = module.platform.cluster_security_group_id
  node_type                = "{CACHE_TYPE}"
}}

module "recordings" {{
  source       = "./modules/recordings"
  bucket       = "{c['bucket']}"
  keep_days    = {p['recording_days']}
  cluster_name = module.platform.cluster_name
}}

# The bucket already holds recordings: adopt it, do not recreate it.
import {{
  to = module.recordings.aws_s3_bucket.this
  id = "{c['bucket']}"
}}
'''


WAVES = [
    ("Foundation", "Build the network and the EKS cluster next to the old servers",
     "No traffic moves", "terraform plan shows only new resources", "Destroy the new resources"),
    ("Recordings", "Adopt the existing bucket into the recordings module, then lock it down",
     "Settings change in place, no objects copied", "Plan shows an import and no replacement of the bucket",
     "Restore the previous bucket settings"),
    ("Session state", "Point services at the new Redis in the quietest call window",
     "Live calls drain first", "No open calls on the old node", "Point services back at redis-01"),
    ("Database", "Replicate PostgreSQL into RDS, then switch the connection string",
     "Short write pause at cutover", "Replication lag is zero and row counts match",
     "Switch back to pg-01, kept read-only for one week"),
    ("Services", "Move transcription, agent-assist and summaries to EKS",
     "Weighted DNS at 10%, 50%, then 100%", "Error rate and response time match the old hosts at each step",
     "Set the new weight to 0"),
    ("Retire", "Stop the five servers and delete the open SSH rule and the wide role",
     "After one quiet week", "No connections to the old hosts for seven days", "Start the stopped instances"),
]


def waves() -> list[dict]:
    return [dict(zip(("name", "work", "cutover", "gate", "rollback"), w), number=i) for i, w in enumerate(WAVES)]


def findings() -> list[dict]:
    return [dict(zip(("area", "severity", "where", "problem", "fix"), f)) for f in FINDINGS]


def build(client: str, volume: float) -> dict:
    c = CLIENTS[client]
    p = PROFILES[c["profile"]]
    sizing = size_nodes(volume, p["az_count"])
    costs = target_costs(sizing["nodes"], p["az_count"])
    return {
        "client": c, "profile": p, "volume": volume, "sizing": sizing, "costs": costs,
        "today_monthly": today_cost(), "target_monthly": sum(r["monthly"] for r in costs),
        "waves": waves(), "main_tf": main_tf(client, sizing["nodes"]),
    }
