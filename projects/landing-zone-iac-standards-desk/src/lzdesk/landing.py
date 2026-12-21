import ipaddress
import re

from .standards import report

ENVS = ("prod", "staging", "dev", "sandbox")
REGIONS = {
    "aws": ("us-east-1", "us-west-2", "eu-west-1"),
    "azure": ("eastus2", "westus3", "westeurope"),
}
SLUG = re.compile(r"^[a-z][a-z0-9-]{1,23}$")


class PlanError(ValueError):
    pass


def allocate(base: str, regions: list[str], envs: list[str]) -> dict:
    try:
        net = ipaddress.ip_network(base, strict=True)
    except ValueError as e:
        raise PlanError(f"base_cidr: {e}") from e
    if net.version != 4 or not net.is_private or not 8 <= net.prefixlen <= 16:
        raise PlanError("base_cidr must be a private IPv4 block between /8 and /16")
    blocks = list(net.subnets(new_prefix=22))
    need = len(regions) * (2 + len(envs))
    if need > len(blocks):
        raise PlanError(f"{base} holds {len(blocks)} x /22 but this plan needs {need}")
    out, i = [], 0
    for region in regions:
        hub = ipaddress.ip_network((blocks[i].network_address, 23))
        i += 2
        spokes = []
        for env in envs:
            spokes.append({"env": env, "cidr": str(blocks[i]), "hosts": blocks[i].num_addresses - 5})
            i += 1
        out.append({"region": region, "hub": str(hub), "spokes": spokes})
    nets = [ipaddress.ip_network(r["hub"]) for r in out] + [ipaddress.ip_network(s["cidr"]) for r in out for s in r["spokes"]]
    overlap = any(a.overlaps(b) for n, a in enumerate(nets) for b in nets[n + 1:])
    return {
        "base": str(net),
        "regions": out,
        "used": i,
        "free_blocks": len(blocks) - i,
        "checks": {"no_overlap": not overlap, "all_inside_base": all(n.subnet_of(net) for n in nets), "rfc1918": True},
    }


def hierarchy(cloud: str, product: str, envs: list[str]) -> list[dict]:
    if cloud == "aws":
        return [
            {"node": "Root", "kind": "organization", "children": [
                {"node": "Security", "kind": "OU", "children": [{"node": "log-archive", "kind": "account"}, {"node": "audit", "kind": "account"}]},
                {"node": "Infrastructure", "kind": "OU", "children": [{"node": "network", "kind": "account"}, {"node": "shared-services", "kind": "account"}]},
                {"node": f"Workloads-{product}", "kind": "OU", "children": [{"node": f"{product}-{e}", "kind": "account"} for e in envs if e != "sandbox"]},
                {"node": "Sandbox", "kind": "OU", "children": [{"node": f"{product}-sandbox", "kind": "account"}] if "sandbox" in envs else []},
            ]}
        ]
    return [
        {"node": "Tenant root", "kind": "management group", "children": [
            {"node": "platform", "kind": "management group", "children": [
                {"node": "connectivity", "kind": "subscription"}, {"node": "identity", "kind": "subscription"}, {"node": "management", "kind": "subscription"}]},
            {"node": f"landing-zones-{product}", "kind": "management group", "children": [{"node": f"{product}-{e}", "kind": "subscription"} for e in envs if e != "sandbox"]},
            {"node": "sandbox", "kind": "management group", "children": [{"node": f"{product}-sandbox", "kind": "subscription"}] if "sandbox" in envs else []},
        ]}
    ]


def identity(cloud: str, envs: list[str]) -> list[dict]:
    aws = cloud == "aws"
    rows = [
        {"principal": "platform-admins", "scope": "network, shared services", "access": "Administrator, 1 h session, MFA, break-glass only" if aws else "Owner, PIM eligible, 1 h activation, MFA"},
        {"principal": "platform-engineers", "scope": "all environments", "access": "ReadOnly; changes only through the pipeline role" if aws else "Reader; changes only through the pipeline identity"},
        {"principal": "auditors", "scope": "log archive", "access": "read-only on logs, no data plane" if aws else "Log Analytics Reader, no data plane"},
        {"principal": "ci-pipeline", "scope": "per environment", "access": "OIDC federated role per account, no stored keys" if aws else "workload identity federation per subscription, no secrets"},
    ]
    for e in envs:
        rows.append({"principal": f"product-devs-{e}", "scope": e, "access": ("read-only" if e == "prod" else "PowerUser minus IAM") if aws else ("Reader" if e == "prod" else "Contributor minus RBAC writes")})
    return rows


def guardrails(cloud: str, regions: list[str]) -> list[dict]:
    if cloud == "aws":
        return [
            {"name": "deny-leave-org", "type": "SCP", "effect": "deny organizations:LeaveOrganization"},
            {"name": "protect-audit-trail", "type": "SCP", "effect": "deny cloudtrail:StopLogging, config:DeleteConfigurationRecorder"},
            {"name": "region-lock", "type": "SCP", "effect": f"deny all requests outside {', '.join(regions)}"},
            {"name": "no-root-user", "type": "SCP", "effect": "deny actions by the account root user"},
            {"name": "imdsv2-only", "type": "SCP", "effect": "deny ec2:RunInstances without IMDSv2"},
        ]
    return [
        {"name": "allowed-locations", "type": "Azure Policy", "effect": f"deny resources outside {', '.join(regions)}"},
        {"name": "no-public-ip", "type": "Azure Policy", "effect": "deny public IPs on NICs in landing zones"},
        {"name": "require-tags", "type": "Azure Policy", "effect": "deny resources without owner and env tags"},
        {"name": "diagnostics-to-law", "type": "Azure Policy", "effect": "deploy diagnostic settings to the central workspace"},
    ]


def terraform(cloud: str, product: str, regions: list[str], envs: list[str], net: dict) -> str:
    aws = cloud == "aws"
    provider = '    aws = {\n      source  = "hashicorp/aws"\n      version = "~> 5.80"\n    }' if aws else '    azurerm = {\n      source  = "hashicorp/azurerm"\n      version = "~> 4.10"\n    }'
    backend = (
        '  backend "s3" {\n    bucket       = "REPLACE-tfstate"\n    key          = "landing-zone/terraform.tfstate"\n    region       = "us-east-1"\n    use_lockfile = true\n    encrypt      = true\n  }'
        if aws else
        '  backend "azurerm" {\n    resource_group_name  = "rg-tfstate"\n    storage_account_name = "REPLACEtfstate"\n    container_name       = "tfstate"\n    key                  = "landing-zone.tfstate"\n  }'
    )
    lines = [
        "terraform {", '  required_version = ">= 1.6, < 2.0"', "  required_providers {", provider, "  }", backend, "}", "",
        'variable "tags" {', "  type        = map(string)", '  description = "Tags merged into every resource"', f'  default     = {{ owner = "platform", product = "{product}" }}', "}", "",
    ]
    mod = "terraform-aws-modules/vpc/aws" if aws else "Azure/avm-res-network-virtualnetwork/azurerm"
    ver = "5.16.0" if aws else "0.7.1"
    for r in net["regions"]:
        rn = r["region"].replace("-", "_")
        lines += [f'module "hub_{rn}" {{', f'  source  = "{mod}"', f'  version = "{ver}"', f'  name    = "hub-{r["region"]}"', f'  cidr    = "{r["hub"]}"', "  tags    = var.tags", "}", ""]
        for s in r["spokes"]:
            lines += [f'module "{s["env"]}_{rn}" {{', f'  source  = "{mod}"', f'  version = "{ver}"', f'  name    = "{product}-{s["env"]}-{r["region"]}"', f'  cidr    = "{s["cidr"]}"', "  tags    = merge(var.tags, { env = " + f'"{s["env"]}"' + " })", "}", ""]
    lines += ['output "plan_summary" {', '  description = "Hub and spoke CIDRs by region"', "  value       = {", *[f'    "{r["region"]}" = "{r["hub"]}"' for r in net["regions"]], "  }", "}"]
    return "\n".join(lines) + "\n"


def plan(cloud: str, product: str, regions: list[str], envs: list[str], base_cidr: str) -> dict:
    if cloud not in REGIONS:
        raise PlanError("cloud must be aws or azure")
    if not SLUG.match(product):
        raise PlanError("product must be a lowercase slug of 2 to 24 characters")
    regions = list(dict.fromkeys(regions))
    envs = [e for e in ENVS if e in envs]
    if not regions or any(r not in REGIONS[cloud] for r in regions):
        raise PlanError(f"regions must be from {', '.join(REGIONS[cloud])}")
    if not envs:
        raise PlanError("pick at least one environment")
    net = allocate(base_cidr, regions, envs)
    code = terraform(cloud, product, regions, envs, net)
    return {
        "cloud": cloud,
        "product": product,
        "hierarchy": hierarchy(cloud, product, envs),
        "network": net,
        "identity": identity(cloud, envs),
        "guardrails": guardrails(cloud, regions),
        "terraform": code,
        "standards_check": report(code, root=True),
    }
