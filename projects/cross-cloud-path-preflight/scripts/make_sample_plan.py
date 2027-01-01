"""Make the sample plan with the real Terraform providers, without a cloud account.

    python3 scripts/make_sample_plan.py TERRAFORM PROVIDER_MIRROR OUT.json

Today's estate is planned first and written to a state file with invented ids, a few rounds until
every reference is known. Then the change is planned on top of that state. Nothing is refreshed or
applied. The Azure provider insists on a token, so a stub on localhost hands out an unsigned one.
"""

import base64
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "terraform"
SUB = "00000000-0000-0000-0000-000000000001"
NET = "Microsoft.Network"
AZURE_KIND = {
    "azurerm_virtual_network": "virtualNetworks",
    "azurerm_public_ip": "publicIPAddresses",
    "azurerm_firewall": "azureFirewalls",
    "azurerm_firewall_policy": "firewallPolicies",
    "azurerm_route_table": "routeTables",
    "azurerm_network_security_group": "networkSecurityGroups",
    "azurerm_private_endpoint": "privateEndpoints",
    "azurerm_private_dns_zone": "privateDnsZones",
    "azurerm_private_dns_resolver": "dnsResolvers",
    "azurerm_virtual_network_gateway": "virtualNetworkGateways",
    "azurerm_local_network_gateway": "localNetworkGateways",
    "azurerm_virtual_network_gateway_connection": "connections",
}
AWS_PREFIX = {
    "aws_vpc": "vpc",
    "aws_subnet": "subnet",
    "aws_security_group": "sg",
    "aws_vpc_security_group_ingress_rule": "sgr",
    "aws_vpc_security_group_egress_rule": "sgr",
    "aws_instance": "i",
    "aws_ec2_transit_gateway": "tgw",
    "aws_ec2_transit_gateway_vpc_attachment": "tgw-attach",
    "aws_customer_gateway": "cgw",
    "aws_vpn_connection": "vpn",
    "aws_route_table": "rtb",
    "aws_route_table_association": "rtbassoc",
    "aws_route53_resolver_endpoint": "rslvr-out",
    "aws_route53_resolver_rule": "rslvr-rr",
    "aws_route53_resolver_rule_association": "rslvr-rrassoc",
}
COMPUTED = {
    "azurerm_public_ip.firewall": {"ip_address": "203.0.113.10"},
    "azurerm_public_ip.gateway": {"ip_address": "203.0.113.20"},
    "aws_vpn_connection.azure": {
        "transit_gateway_attachment_id": "tgw-attach-0c0000000000000f1",
        "tunnel1_address": "198.51.100.11",
        "tunnel2_address": "198.51.100.12",
    },
    "aws_ec2_transit_gateway.main": {
        "association_default_route_table_id": "tgw-rtb-0c0000000000000a1",
        "propagation_default_route_table_id": "tgw-rtb-0c0000000000000a1",
    },
}

COLLECTIONS = {
    "capacity_reservation_specification", "child_policies", "cpu_options", "custom_dns_configs", "dns_servers", "ebs_block_device", "egress",
    "enclave_options", "ephemeral_block_device", "firewalls", "ingress", "instance_market_options", "ipv6_addresses",
    "maintenance_options", "metadata_options", "network_interface", "private_dns_name_options",
    "private_dns_zone_configs", "propagating_vgws",
    "protocols", "root_block_device", "routes", "rule_collection_groups", "secondary_private_ips", "security_groups",
    "security_rule", "subnet", "subnets", "vgw_telemetry",
}  # fmt: skip


def make_id(r, number):
    kind, v = r["type"], r["values"]
    if kind.startswith("aws_"):
        if kind in AWS_PREFIX:
            return f"{AWS_PREFIX[kind]}-0c{number:015x}"
        if kind == "aws_ec2_transit_gateway_route":
            return f"{v['transit_gateway_route_table_id']}_{v['destination_cidr_block']}"
        return v["function_name"]
    base = f"/subscriptions/{SUB}/resourceGroups/{v.get('resource_group_name')}/providers/{NET}"
    if kind in AZURE_KIND:
        return f"{base}/{AZURE_KIND[kind]}/{v['name']}"
    if kind in ("azurerm_subnet", "azurerm_virtual_network_peering"):
        child = "subnets" if kind == "azurerm_subnet" else "virtualNetworkPeerings"
        return f"{base}/virtualNetworks/{v['virtual_network_name']}/{child}/{v['name']}"
    if kind == "azurerm_network_security_rule":
        return f"{base}/networkSecurityGroups/{v['network_security_group_name']}/securityRules/{v['name']}"
    if kind == "azurerm_firewall_policy_rule_collection_group":
        return f"{v['firewall_policy_id']}/ruleCollectionGroups/{v['name']}"
    if kind == "azurerm_private_dns_a_record":
        return f"{base}/privateDnsZones/{v['zone_name']}/A/{v['name']}"
    if kind == "azurerm_private_dns_zone_virtual_network_link":
        return f"{base}/privateDnsZones/{v['private_dns_zone_name']}/virtualNetworkLinks/{v['name']}"
    if kind == "azurerm_private_dns_resolver_inbound_endpoint":
        return f"{v['private_dns_resolver_id']}/inboundEndpoints/{v['name']}"
    return v["subnet_id"]


class Token(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        def part(x):
            return base64.urlsafe_b64encode(json.dumps(x).encode()).decode().rstrip("=")

        claims = {"oid": SUB, "appid": SUB, "tid": SUB, "exp": int(time.time()) + 86400}
        body = json.dumps(
            {
                "access_token": f"{part({'alg': 'none', 'typ': 'JWT'})}.{part(claims)}.x",
                "expires_on": str(claims["exp"]),
                "expires_in": "86400",
                "token_type": "Bearer",
                "resource": "https://management.azure.com/",
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET

    def log_message(self, *a):
        pass


def main():
    terraform, mirror, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Token)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as tmp:
        rc = Path(tmp) / "rc"
        rc.write_text(f'provider_installation {{\n filesystem_mirror {{\n path = "{mirror}"\n }}\n}}\n')
        env = os.environ | {
            "TF_CLI_CONFIG_FILE": str(rc),
            "CHECKPOINT_DISABLE": "1",
            "TF_VAR_vpn_shared_key": "sample-only-not-a-real-key",
            "ARM_SUBSCRIPTION_ID": SUB,
            "ARM_TENANT_ID": SUB,
            "ARM_CLIENT_ID": SUB,
            "ARM_USE_MSI": "true",
            "ARM_USE_CLI": "false",
            "ARM_PROVIDER_ENHANCED_VALIDATION": "false",
            "ARM_MSI_ENDPOINT": f"http://127.0.0.1:{server.server_port}/token",
            "AWS_ACCESS_KEY_ID": "offline",
            "AWS_SECRET_ACCESS_KEY": "offline",
            "AWS_EC2_METADATA_DISABLED": "true",
            "NO_PROXY": "127.0.0.1,localhost",
        }
        work = Path(tmp) / "work"
        work.mkdir()

        def use(stage):
            for f in work.glob("*.tf"):
                f.unlink()
            for f in [*ROOT.glob("*.tf"), *(ROOT / stage).glob("*.tf")]:
                shutil.copy(f, work)
            # The sample never signs in to AWS, so the provider's own start-up calls are switched off here only.
            p = work / "providers.tf"
            skip = "".join(f"\n  {k} = true" for k in ("skip_credentials_validation", "skip_requesting_account_id", "skip_metadata_api_check"))
            p.write_text(p.read_text().replace('region = "us-east-1"', 'region = "us-east-1"' + skip))

        def tf(*a):
            r = subprocess.run([terraform, *a], cwd=work, env=env, capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stdout[-3000:] + r.stderr[-6000:])
            return r.stdout

        def plan():
            tf("plan", "-refresh=false", "-input=false", "-lock=false", "-out=plan.bin")
            return json.loads(tf("show", "-json", "plan.bin"))

        use("today")
        tf("init", "-input=false")
        state, done, number = [], {}, 0
        for _ in range(9):
            p = plan()
            new, known = 0, dict(done)
            for rc_ in p["resource_changes"]:
                if rc_["address"] in done or rc_["mode"] != "managed":
                    continue
                cfg = next(c for c in p["configuration"]["root_module"]["resources"] if c["type"] == rc_["type"] and c["name"] == rc_["name"])
                if any(waits(e, known) for e in cfg.get("expressions", {}).values()):
                    continue
                number += 1
                after = rc_["change"]["after"]
                values = {k: fill(after.get(k), u) for k, u in rc_["change"]["after_unknown"].items()}
                values = after | values | {k: [] for k in values if k in COLLECTIONS and values[k] is None}
                if "tags_all" in values:
                    values["tags_all"] = values.get("tags") or {}
                if rc_["type"] == "aws_lambda_function":
                    values["architectures"] = ["x86_64"]
                values |= COMPUTED.get(rc_["address"], {})
                if rc_["type"] == "azurerm_private_endpoint":
                    values["private_service_connection"][0]["private_connection_resource_alias"] = ""
                if rc_["type"] == "azurerm_firewall":
                    values["ip_configuration"][0]["private_ip_address"] = "10.10.1.4"
                values["id"] = make_id({"type": rc_["type"], "values": values}, number)
                for k in ("default_security_group_id", "main_route_table_id", "default_route_table_id", "default_network_acl_id"):
                    if k in values:
                        values[k] = f"{ {'s': 'sg', 'm': 'rtb', 'd': 'rtb', 'a': 'acl'}[k[0] if 'acl' not in k and 'security' not in k else ('a' if 'acl' in k else 's')]}-0d{number:015x}"
                if "security_group_rule_id" in values:
                    values["security_group_rule_id"] = values["id"]
                version = next(x for x in p["planned_values"]["root_module"]["resources"] if x["address"] == rc_["address"])["schema_version"]
                secret = [[{"type": "get_attr", "value": k}] for k, v in rc_["change"]["after_sensitive"].items() if v is True]
                inst = {"schema_version": version, "attributes": values, "sensitive_attributes": secret}
                if "index" in rc_:
                    inst["index_key"] = rc_["index"]
                provider = f'provider["{rc_["provider_name"]}"]'
                same = next((s for s in state if s["type"] == rc_["type"] and s["name"] == rc_["name"]), None)
                if same:
                    same["instances"].append(inst)
                else:
                    state.append({"mode": "managed", "type": rc_["type"], "name": rc_["name"], "provider": provider, "instances": [inst]})
                done[rc_["address"]] = done[f"{rc_['type']}.{rc_['name']}"] = True
                new += 1
            for s in state:
                if any("index_key" in i for i in s["instances"]):
                    s["each"] = "map"
            (work / "terraform.tfstate").write_text(
                json.dumps({"version": 4, "terraform_version": "1.9.8", "serial": 1, "lineage": "sample", "outputs": {}, "resources": state})
            )
            print("in state:", len(done), "new:", new, file=sys.stderr)
            if not new:
                break
        use("change")
        p = plan()
        for r in p["resource_changes"]:
            if r["change"]["actions"] != ["no-op"]:
                print(r["change"]["actions"], r["address"], file=sys.stderr)
        # Only what the check reads is kept: the changes, the references between resources, the version.
        keep = {"format_version": p["format_version"], "terraform_version": p["terraform_version"]}
        keep["resource_changes"] = p["resource_changes"]
        keep["configuration"] = {"root_module": p["configuration"]["root_module"]}
        text = json.dumps(keep, indent=1)
        Path(out).write_text(text.replace("sample-only-not-a-real-key", "REDACTED") + "\n")


def fill(value, unknown):
    """What a provider would have stored for computed values: nothing at the top, empty text inside blocks."""
    if isinstance(unknown, list) and isinstance(value, list):
        return [fill(v, u) for v, u in zip(value, unknown, strict=False)]
    if isinstance(unknown, dict) and isinstance(value, dict):
        return value | {k: "" if u is True else fill(value.get(k), u) for k, u in unknown.items()}
    return None if unknown is True else value


def waits(expr, done):
    """True when an expression refers to a resource that is not in the state yet."""
    if isinstance(expr, list):
        return any(waits(e, done) for e in expr)
    if not isinstance(expr, dict):
        return False
    for ref in expr.get("references", []):
        parts = ref.split(".")
        if parts[0].startswith(("aws_", "azurerm_")) and len(parts) > 1 and f"{parts[0]}.{parts[1].split('[')[0]}" not in done:
            return True
    return any(waits(v, done) for k, v in expr.items() if k != "references")


if __name__ == "__main__":
    main()
