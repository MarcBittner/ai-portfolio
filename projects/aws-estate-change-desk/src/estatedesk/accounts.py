import ipaddress

from pydantic import BaseModel, Field

from .notice import change_notice

MAIN_CIDR = "10.0.0.0/16"
ACCOUNTS = {
    "prod": "10.20.0.0/16",
    "test": "10.30.0.0/16",
    "dev": "10.40.0.0/16",
    "dmz": "10.50.0.0/16",
}
SHARED_CIDR = "10.10.0.0/16"


def _w(wid, name, target, cidr, depends=(), keys=0, default_key=False, bucket="", cert="", public=False):
    return {"id": wid, "name": name, "target": target, "cidr": cidr, "depends": list(depends), "keys": keys,
            "default_key": default_key, "bucket": bucket, "cert": cert, "public": public}


WORKLOADS = {w["id"]: w for w in [
    _w("files", "Client file delivery", "dmz", "10.50.0.0/20", ["jobs"], keys=2, bucket="example-client-files",
       cert="files.example.com", public=True),
    _w("portal", "Client portal", "prod", "10.0.16.0/20", ["reports"], cert="portal.example.com", public=True),
    _w("reports", "Reporting database and API", "prod", "10.20.32.0/20", ["jobs"], default_key=True,
       cert="reports.example.com"),
    _w("jobs", "Scheduled data workflows", "prod", "10.20.48.0/20", keys=1),
    _w("staging", "Staging stack", "test", "10.30.0.0/20", bucket="example-staging-assets"),
]}


class Move(BaseModel):
    workload: str
    target: str = Field(pattern="^(prod|test|dev|dmz)$")
    cidr: str = Field(max_length=18)
    moved: list[str] = Field(default_factory=list, max_length=20)


def assess(move: Move) -> dict:
    w = WORKLOADS[move.workload]
    cidr = ipaddress.IPv4Network(move.cidr, strict=True)
    checks = []

    def add(level, title, detail):
        checks.append({"level": level, "title": title, "detail": detail})

    taken = {"main": MAIN_CIDR, "shared": SHARED_CIDR, **ACCOUNTS}
    clash = [f"{n} ({c})" for n, c in taken.items() if n != move.target and cidr.overlaps(ipaddress.IPv4Network(c))]
    if clash:
        add("block", "Address range overlaps",
            f"{cidr} overlaps {', '.join(clash)}. The Transit Gateway cannot route two copies of one range.")
    elif not cidr.subnet_of(ipaddress.IPv4Network(ACCOUNTS[move.target])):
        add("block", "Address range outside the account", f"Use a block inside {ACCOUNTS[move.target]}.")
    else:
        add("ok", "Address range is free", f"{cidr} sits inside the {move.target} block.")
    if w["public"] and move.target not in ("prod", "dmz"):
        add("block", "Customer traffic in a non-production account", f"{w['name']} is internet facing.")
    if w["default_key"]:
        add("block", "Snapshots cannot leave the main account",
            "Encrypted with the AWS managed key. Copy them under a customer managed key and share that key.")
    if w["keys"]:
        add("fix", f"{w['keys']} long-lived IAM user access key(s)",
            "Replace with an instance or task role. People sign in through SSO with expiring sessions.")
    if w["bucket"]:
        add("fix", f"S3 bucket {w['bucket']} cannot change owner",
            "Create a new bucket, replicate the objects with owner override, then switch writers.")
    if w["cert"]:
        add("fix", f"ACM certificate for {w['cert']} cannot move",
            f"Request a new one in {move.target} and validate it in DNS before cutover.")
    for dep in w["depends"]:
        name = WORKLOADS[dep]["name"]
        if dep in move.moved:
            add("ok", f"Dependency already moved: {name}", "Reached over the Transit Gateway in its new account.")
        elif move.target == "dmz":
            add("block", f"DMZ would call into main: {name}",
                "A DMZ spoke must not have a route into the main account. Move the dependency first.")
        else:
            add("fix", f"Temporary route to main for {name}",
                "Add it for this wave and remove it when the dependency moves.")
    blocked = any(c["level"] == "block" for c in checks)
    fixes = [c["title"] for c in checks if c["level"] == "fix"]
    notice = change_notice(
        f"Move {w['name']} from the main account to {move.target}",
        [f"New VPC {cidr} attached to the Transit Gateway", *fixes],
        ["Short write freeze at cutover while data syncs. Announce the window to Sales and Support."]
        if w["bucket"] or w["default_key"] else ["DNS cutover. No data copy is expected."],
        ["Point DNS back at the main account copy, which stays running for 7 days."],
        ["Health check passes on the new endpoint", "Flow logs show no rejected traffic for 30 minutes",
         "No access key from the old account is used after cutover (CloudTrail)"],
    )
    return {"workload": w, "blocked": blocked, "checks": checks, "notice": notice,
            "terraform": "" if blocked else terraform(w, move.target, str(cidr))}


def terraform(w: dict, target: str, cidr: str) -> str:
    n = w["id"]
    return f'''variable "transit_gateway_id" {{
  type = string
}}

variable "spoke_route_table_id" {{
  type = string
}}

variable "hub_route_table_id" {{
  type = string
}}

resource "aws_vpc" "{n}" {{
  cidr_block           = "{cidr}"
  enable_dns_hostnames = true

  tags = {{
    Name  = "{target}-{n}"
    Owner = "cloud-infrastructure"
  }}
}}

resource "aws_subnet" "{n}" {{
  for_each = {{ a = 0, b = 1 }}

  vpc_id            = aws_vpc.{n}.id
  cidr_block        = cidrsubnet(aws_vpc.{n}.cidr_block, 2, each.value)
  availability_zone = "us-east-1${{each.key}}"
}}

resource "aws_ec2_transit_gateway_vpc_attachment" "{n}" {{
  transit_gateway_id = var.transit_gateway_id
  vpc_id             = aws_vpc.{n}.id
  subnet_ids         = [for s in aws_subnet.{n} : s.id]

  transit_gateway_default_route_table_association = false
  transit_gateway_default_route_table_propagation = false
}}

resource "aws_ec2_transit_gateway_route_table_association" "{n}" {{
  transit_gateway_attachment_id  = aws_ec2_transit_gateway_vpc_attachment.{n}.id
  transit_gateway_route_table_id = var.spoke_route_table_id
}}

resource "aws_ec2_transit_gateway_route_table_propagation" "{n}" {{
  transit_gateway_attachment_id  = aws_ec2_transit_gateway_vpc_attachment.{n}.id
  transit_gateway_route_table_id = var.hub_route_table_id
}}
'''
