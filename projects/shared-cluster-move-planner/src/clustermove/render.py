from __future__ import annotations

from .planner import NODES, Settings


def node_pools(result: dict) -> str:
    size = result["node"]["type"]
    cpu, mem, _ = NODES[size]
    blocks = [f"# {size}: {cpu} vCPU, {mem} GiB. Instance type is a placeholder for your cloud."]
    for pool in result["pools"]:
        count = len(pool["nodes"]) + pool["spare"]
        taint = (
            '\n  taint {\n    key    = "data-class"\n    value  = "regulated"\n    effect = "NO_SCHEDULE"\n  }'
            if pool["pool"] == "regulated"
            else ""
        )
        blocks.append(
            f'''resource "aws_eks_node_group" "{pool["pool"]}" {{
  cluster_name    = var.cluster_name
  node_group_name = "{pool["pool"]}"
  node_role_arn   = var.node_role_arn
  subnet_ids      = var.private_subnet_ids
  instance_types  = [var.instance_type]
  labels          = {{ pool = "{pool["pool"]}" }}

  scaling_config {{
    desired_size = {count}
    min_size     = {count}
    max_size     = {count + 2}
  }}{taint}
}}'''
        )
    return "\n\n".join(blocks) + "\n"


def tenant(result: dict, name: str, settings: Settings) -> str:
    t = next(t for t in result["tenants"] if t["name"] == name)
    pool = "regulated" if settings.separate_regulated and t["class"] == "regulated" else "shared"
    cpu_m, mem = round(t["cpu"] * 1000), int(t["mem"])
    return f'''resource "kubernetes_namespace" "{name}" {{
  metadata {{
    name = "t-{name}"
    labels = {{
      tenant       = "{name}"
      "data-class" = "{t["class"]}"
      pool         = "{pool}"
      "pod-security.kubernetes.io/enforce" = "restricted"
    }}
  }}
}}

resource "kubernetes_resource_quota" "{name}" {{
  metadata {{
    name      = "quota"
    namespace = kubernetes_namespace.{name}.metadata[0].name
  }}
  spec {{
    hard = {{
      "requests.cpu"    = "{cpu_m}m"
      "requests.memory" = "{mem}Gi"
      "limits.memory"   = "{mem}Gi"
    }}
  }}
}}

resource "kubernetes_network_policy" "{name}" {{
  metadata {{
    name      = "same-tenant-only"
    namespace = kubernetes_namespace.{name}.metadata[0].name
  }}
  spec {{
    pod_selector {{}}
    policy_types = ["Ingress", "Egress"]
    ingress {{
      from {{
        pod_selector {{}}
      }}
    }}
    egress {{
      to {{
        pod_selector {{}}
      }}
    }}
    egress {{
      to {{
        namespace_selector {{
          match_labels = {{ "kubernetes.io/metadata.name" = "kube-system" }}
        }}
      }}
      ports {{
        port     = "53"
        protocol = "UDP"
      }}
    }}
  }}
}}
'''
