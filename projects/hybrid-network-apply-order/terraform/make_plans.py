"""Rebuild the sample plans with the real Terraform and providers, without a cloud account.

A plan needs a state to compare with. The state for `before/` is grown one layer at a time: plan,
give every resource whose inputs are now known an invented id, write it to the state, plan again.
Then `after/` is planned against that state. Nothing is refreshed and no cloud API is called; the
Azure provider insists on a token, so a local stand-in for the identity endpoint hands it one.

    python3 make_plans.py [aws|azure ...]      needs terraform on the PATH
"""

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "src" / "applyorder" / "sample"
PREFIX = {
    "aws_vpc": "vpc", "aws_subnet": "subnet", "aws_ec2_transit_gateway": "tgw", "aws_ec2_transit_gateway_route_table": "tgw-rtb",
    "aws_customer_gateway": "cgw", "aws_vpn_connection": "vpn", "aws_route_table": "rtb", "aws_network_acl": "acl",
    "aws_security_group": "sg", "aws_instance": "i", "aws_ec2_transit_gateway_vpc_attachment": "tgw-attach",
}
TUNNELS = {"dc": "198.51.100.10", "branch": "198.51.100.40"}


class Token(BaseHTTPRequestHandler):
    def do_GET(self):
        part = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()  # noqa: E731
        zero = "00000000-0000-0000-0000-000000000000"
        jwt = f"{part({'alg': 'none'})}.{part({'oid': zero, 'tid': zero, 'appid': zero, 'exp': int(time.time()) + 3600})}.x"
        body = json.dumps({"access_token": jwt, "expires_in": "3600", "expires_on": str(int(time.time()) + 3600), "token_type": "Bearer", "resource": "offline"})
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass


def fake_id(kind, name, values):
    digest = hashlib.sha256(f"{kind}.{name}".encode()).hexdigest()[:17]
    if kind.startswith("azurerm_"):
        return azure_id(kind, values)
    return f"{PREFIX.get(kind, kind.removeprefix('aws_').replace('_', '-'))}-0{digest[:16]}"


def azure_id(kind, v):
    root = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/"
    net = f"{root}{v.get('resource_group_name')}/providers/Microsoft.Network/"
    return {
        "azurerm_resource_group": f"{root}{v['name']}" if "name" in v else "",
        "azurerm_virtual_network": f"{net}virtualNetworks/{v.get('name')}",
        "azurerm_subnet": f"{net}virtualNetworks/{v.get('virtual_network_name')}/subnets/{v.get('name')}",
        "azurerm_public_ip": f"{net}publicIPAddresses/{v.get('name')}",
        "azurerm_virtual_network_gateway": f"{net}virtualNetworkGateways/{v.get('name')}",
        "azurerm_virtual_network_gateway_connection": f"{net}connections/{v.get('name')}",
        "azurerm_local_network_gateway": f"{net}localNetworkGateways/{v.get('name')}",
        "azurerm_network_security_group": f"{net}networkSecurityGroups/{v.get('name')}",
        "azurerm_network_security_rule": f"{net}networkSecurityGroups/{v.get('network_security_group_name')}/securityRules/{v.get('name')}",
        "azurerm_subnet_network_security_group_association": v.get("subnet_id"),
    }[kind]


def empty(block, name):
    """What a computed attribute holds when the cloud has nothing to say about it."""
    kind = block["attributes"].get(name, {}).get("type", ["list"])
    return None if isinstance(kind, str) else {} if kind[0] == "map" else []


class Workspace:
    def __init__(self, config, state, env):
        self.dir = Path(tempfile.mkdtemp())
        shutil.copy(config / "main.tf", self.dir)
        if state:
            (self.dir / "terraform.tfstate").write_text(json.dumps(state))
        self.env = env
        self.tf("init", "-input=false")

    def tf(self, *args):
        run = subprocess.run(["terraform", *args], cwd=self.dir, env=self.env, capture_output=True, text=True)
        if run.returncode:
            sys.exit(run.stderr)
        return run.stdout

    def plan(self):
        self.tf("plan", "-refresh=false", "-input=false", "-out=p")
        return json.loads(self.tf("show", "-json", "p"))


def grow_state(config, env):
    ws = Workspace(config, None, env)
    schemas = {}
    for provider in json.loads(ws.tf("providers", "schema", "-json"))["provider_schemas"].values():
        schemas |= provider["resource_schemas"]
    state = {"version": 4, "terraform_version": "1.9.8", "serial": 1, "lineage": "sample", "outputs": {}, "resources": []}
    while True:
        plan = ws.plan()
        todo = [c for c in plan["resource_changes"] if c["change"]["actions"] == ["create"]]
        if not todo:
            left = [c["address"] for c in plan["resource_changes"] if c["change"]["actions"] != ["no-op"]]
            if left:
                sys.exit(f"the before state still has changes: {left}")
            return state
        written = {r["address"]: r for r in plan["configuration"]["root_module"]["resources"]}
        for change in todo:
            given = set(written[change["address"]]["expressions"])
            unknown = {k for k, v in change["change"]["after_unknown"].items() if v is True}
            if any("true" in json.dumps(change["change"]["after_unknown"].get(k)) for k in given):
                continue
            kind, name = change["type"], change["name"]
            values = {**change["change"]["after"], **{k: empty(schemas[kind]["block"], k) for k in unknown}}
            values["id"] = fake_id(kind, name, values)
            if kind == "aws_vpn_connection":
                values |= {"transit_gateway_attachment_id": fake_id("aws_ec2_transit_gateway_vpc_attachment", name, {}), "tunnel1_address": TUNNELS[name]}
            state["resources"].append({
                "mode": "managed", "type": kind, "name": name, "provider": f'provider["{change["provider_name"]}"]',
                "instances": [{
                    "schema_version": schemas[kind]["version"], "attributes": values,
                    "sensitive_attributes": [[{"type": "get_attr", "value": k}] for k, a in schemas[kind]["block"]["attributes"].items() if a.get("sensitive")],
                    "dependencies": sorted(references(written[change["address"]]["expressions"])),
                }],
            })
        state["serial"] += 1
        (ws.dir / "terraform.tfstate").write_text(json.dumps(state))


def references(node):
    if isinstance(node, dict):
        found = {".".join(r.split(".")[:2]) for r in node.get("references", []) if not r.startswith("var.")}
        return found.union(*(references(v) for k, v in node.items() if k != "references"))
    if isinstance(node, list):
        return set().union(*(references(v) for v in node))
    return set()


def main(clouds):
    server = HTTPServer(("127.0.0.1", 0), Token)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ | {"ARM_USE_MSI": "true", "ARM_MSI_ENDPOINT": f"http://127.0.0.1:{server.server_port}/token", "ARM_TENANT_ID": "00000000-0000-0000-0000-000000000000"}
    OUT.mkdir(parents=True, exist_ok=True)
    for cloud in clouds:
        state = grow_state(HERE / cloud / "before", env)
        for target in sorted(p.name for p in (HERE / cloud).iterdir() if p.name != "before"):
            plan = Workspace(HERE / cloud / target, state, env).plan()
            plan.pop("timestamp", None)
            name = f"{cloud}.json" if target == "after" else f"{cloud}-{target}.json"
            (OUT / name).write_text(json.dumps(plan, indent=1) + "\n")
            print(name, [(c["address"], c["change"]["actions"]) for c in plan["resource_changes"] if c["change"]["actions"] != ["no-op"]])


if __name__ == "__main__":
    main(sys.argv[1:] or ["aws", "azure"])
