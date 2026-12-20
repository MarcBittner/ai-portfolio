FLEET = {
    "clusters": [
        {"name": "eks-dev-us-west-2", "env": "dev",
         "nodepools": [{"name": "default", "limits_cpu": 200, "capacity": ["spot", "on-demand"], "instance_families": ["m6i", "m7g", "c6i"], "disruption_budget": "20%"}],
         "cilium": {"version": "1.16.3", "default_deny": False, "hubble": True},
         "argocd_apps": [{"name": "ingest-api", "sync": "Synced", "auto_sync": True, "target_revision": "main"}]},
        {"name": "eks-prod-us-east-1", "env": "prod",
         "nodepools": [
             {"name": "stateless", "limits_cpu": 4000, "capacity": ["spot", "on-demand"], "instance_families": ["m6i", "m7i", "c6i", "c7i"], "disruption_budget": "10%"},
             {"name": "data", "limits_cpu": 0, "capacity": ["spot"], "instance_families": ["i4i", "i3en"], "runs_stateful": True}],
         "cilium": {"version": "1.14.9", "default_deny": False, "hubble": False},
         "argocd_apps": [
             {"name": "ingest-api", "sync": "OutOfSync", "auto_sync": True, "target_revision": "main", "prune_protected": False},
             {"name": "clickhouse-operator", "sync": "OutOfSync", "auto_sync": False, "target_revision": "v0.24.0"},
             {"name": "replay-workers", "sync": "Synced", "auto_sync": True, "target_revision": "HEAD"}]},
        {"name": "eks-prod-eu-west-1", "env": "prod",
         "nodepools": [{"name": "stateless", "limits_cpu": 2000, "capacity": ["on-demand"], "instance_families": ["m6i", "m7i", "c6i"], "disruption_budget": "10%"}],
         "cilium": {"version": "1.16.3", "default_deny": True, "hubble": True},
         "argocd_apps": [{"name": "ingest-api", "sync": "Synced", "auto_sync": True, "target_revision": "v2.41.0", "prune_protected": True}]},
    ]
}

ORG = {
    "security_account": "sec",
    "accounts": [
        {"id": "111", "name": "sec", "vpcs": [], "scp_attached": True},
        {"id": "222", "name": "prod-us", "vpcs": [{"name": "main", "cidr": "10.20.0.0/16"}], "scp_attached": True},
        {"id": "333", "name": "prod-eu", "vpcs": [{"name": "main", "cidr": "10.30.0.0/16"}], "scp_attached": True},
        {"id": "444", "name": "data", "vpcs": [{"name": "warehouse", "cidr": "10.20.128.0/17"}], "scp_attached": False},
        {"id": "555", "name": "dev", "vpcs": [{"name": "main", "cidr": "10.50.0.0/16"}], "scp_attached": True},
    ],
    "links": [
        {"a": "prod-us", "b": "data", "routes_a": ["10.20.128.0/17"], "routes_b": []},
        {"a": "prod-us", "b": "prod-eu", "routes_a": ["10.30.0.0/16"], "routes_b": ["10.20.0.0/16"]},
    ],
    "must_reach": [
        {"from": "prod-eu", "to": "data", "why": "EU ingestion writes to the warehouse"},
        {"from": "dev", "to": "prod-us", "why": "smoke tests"},
    ],
    "roles": [
        {"account": "data", "name": "etl-writer", "trusts": "account:222"},
        {"account": "prod-us", "name": "vendor-metrics", "trusts": "account:999", "third_party": True},
        {"account": "dev", "name": "ci-deploy", "trusts": "account:555", "admin": True},
        {"account": "prod-eu", "name": "break-glass", "trusts": "*"},
    ],
}

REPO = {
    "modules": {"modules/eks-cluster": {"canary": "dev/us-west-2"}, "modules/vpc": {"canary": "dev/us-west-2"}},
    "units": [
        {"path": "dev/us-west-2/vpc", "module": "modules/vpc"},
        {"path": "dev/us-west-2/eks", "module": "modules/eks-cluster", "deps": ["dev/us-west-2/vpc"]},
        {"path": "prod/us-east-1/vpc", "module": "modules/vpc"},
        {"path": "prod/us-east-1/eks", "module": "modules/eks-cluster", "deps": ["prod/us-east-1/vpc"]},
        {"path": "prod/us-east-1/rds-metadata", "stateful": "RDS Postgres", "deps": ["prod/us-east-1/vpc"]},
        {"path": "prod/eu-west-1/vpc", "module": "modules/vpc", "locked_by": "plan run 8841 (23 min ago)"},
        {"path": "prod/eu-west-1/eks", "module": "modules/eks-cluster", "deps": ["prod/eu-west-1/vpc"]},
        {"path": "shared/iam-roles"},
    ],
}

CHANGES = {
    "Bump the EKS module (shared by 3 units)": ["modules/eks-cluster/karpenter.tf"],
    "Tweak one dev VPC": ["dev/us-west-2/vpc/terragrunt.hcl"],
    "Change the prod VPC (database depends on it)": ["prod/us-east-1/vpc/terragrunt.hcl"],
    "Docs only": ["README.md", "docs/runbook.md"],
}
