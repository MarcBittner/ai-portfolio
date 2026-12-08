"""Fix operations. One op = one console edit, with the click path, the CLI and the Terraform equivalent, and a function that applies it to an account copy."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class Op:
    summary: str
    steps: list[dict]
    cli: str
    terraform: str
    apply: Callable[[dict], None]
    args: dict = field(default_factory=dict)


def _step(service: str, path: list[str], action: str, resource: str, field_: str = "", value: str = "") -> dict:
    return {"service": service, "path": path, "action": action, "resource": resource, "field": field_, "value": value}


def assign_eip(a: dict, iid: str) -> Op:
    return Op(f"Give {iid} a public address", [
        _step("EC2", ["EC2", "Network & Security", "Elastic IPs"], "Choose Allocate Elastic IP address, then Allocate", iid, "Public IPv4 address pool", "Amazon's pool"),
        _step("EC2", ["EC2", "Network & Security", "Elastic IPs"], "Select the new address, Actions > Associate Elastic IP address", iid, "Instance", iid)],
        f"aws ec2 allocate-address --domain vpc\naws ec2 associate-address --instance-id {iid} --allocation-id <eipalloc-from-previous-command>",
        f'resource "aws_eip" "web" {{\n  domain   = "vpc"\n  instance = "{iid}"\n}}',
        lambda acct: acct["instances"][iid].update(public_ip=True), {"instance": iid})


def add_route(a: dict, rtb: str, igw: str) -> Op:
    return Op(f"Route 0.0.0.0/0 from {rtb} to {igw}", [
        _step("VPC", ["VPC", "Virtual private cloud", "Route tables"], "Select the route table, open the Routes tab, choose Edit routes", rtb),
        _step("VPC", ["VPC", "Virtual private cloud", "Route tables", rtb, "Edit routes"], "Add route", rtb, "Destination", "0.0.0.0/0"),
        _step("VPC", ["VPC", "Virtual private cloud", "Route tables", rtb, "Edit routes"], "Pick the target type Internet Gateway, choose it, Save changes", igw, "Target", igw)],
        f"aws ec2 create-route --route-table-id {rtb} --destination-cidr-block 0.0.0.0/0 --gateway-id {igw}",
        f'resource "aws_route" "default_inet" {{\n  route_table_id         = "{rtb}"\n  destination_cidr_block = "0.0.0.0/0"\n  gateway_id             = "{igw}"\n}}',
        lambda acct: acct["route_tables"][rtb]["routes"].append({"dest": "0.0.0.0/0", "target": igw}), {"route_table": rtb})


def nacl_delete_rule(a: dict, acl: str, num: int) -> Op:
    def apply(acct: dict) -> None:
        r = acct["nacls"][acl]["rules"]
        r[:] = [x for x in r if not (x["num"] == num and not x["egress"])]
    return Op(f"Delete inbound rule {num} from {acl}", [
        _step("VPC", ["VPC", "Security", "Network ACLs"], "Select the ACL, open the Inbound rules tab, choose Edit inbound rules", acl),
        _step("VPC", ["VPC", "Security", "Network ACLs", acl, "Edit inbound rules"], "Remove the DENY rule, Save changes", acl, "Rule number", str(num))],
        f"aws ec2 delete-network-acl-entry --network-acl-id {acl} --rule-number {num} --ingress",
        f"# remove the aws_network_acl_rule with rule_number = {num} for {acl}",
        apply, {"acl": acl, "rule": num})


def sg_add_ingress(a: dict, sg: str, port: int, cidr: str) -> Op:
    return Op(f"Allow tcp/{port} from {cidr} on {sg}", [
        _step("EC2", ["EC2", "Network & Security", "Security Groups"], "Select the group, open Inbound rules, choose Edit inbound rules", sg),
        _step("EC2", ["EC2", "Network & Security", "Security Groups", sg, "Edit inbound rules"], "Add rule: Type SSH, Source Custom, then the single address", sg, "Source", cidr),
        _step("EC2", ["EC2", "Network & Security", "Security Groups", sg, "Edit inbound rules"], "Save rules", sg)],
        f"aws ec2 authorize-security-group-ingress --group-id {sg} --protocol tcp --port {port} --cidr {cidr}",
        f'resource "aws_vpc_security_group_ingress_rule" "ssh" {{\n  security_group_id = "{sg}"\n  ip_protocol       = "tcp"\n  from_port         = {port}\n  to_port           = {port}\n  cidr_ipv4         = "{cidr}"\n}}',
        lambda acct: acct["security_groups"][sg]["ingress"].append({"proto": "tcp", "from": port, "to": port, "cidr": cidr}), {"sg": sg, "cidr": cidr})


def sg_add_egress(a: dict, sg: str, port: int) -> Op:
    return Op(f"Allow outbound tcp/{port} on {sg}", [
        _step("EC2", ["EC2", "Network & Security", "Security Groups"], "Select the group, open Outbound rules, choose Edit outbound rules", sg),
        _step("EC2", ["EC2", "Network & Security", "Security Groups", sg, "Edit outbound rules"], "Add rule: Type HTTPS, Destination the S3 managed prefix list, Save rules", sg, "Destination", "pl-s3 (com.amazonaws.us-east-1.s3)")],
        f"aws ec2 authorize-security-group-egress --group-id {sg} --protocol tcp --port {port} --cidr 0.0.0.0/0",
        f'resource "aws_vpc_security_group_egress_rule" "https" {{\n  security_group_id = "{sg}"\n  ip_protocol       = "tcp"\n  from_port         = {port}\n  to_port           = {port}\n  prefix_list_id    = data.aws_prefix_list.s3.id\n}}',
        lambda acct: acct["security_groups"][sg]["egress"].append({"proto": "tcp", "from": port, "to": port, "cidr": "pl-s3"}), {"sg": sg})


def policy_resource_add(a: dict, role: str, policy: str, arn: str) -> Op:
    def apply(acct: dict) -> None:
        for st in acct["roles"][role]["policies"][policy]["Statement"]:
            if st["Effect"] == "Allow":
                st["Resource"] = [*st["Resource"], arn]
    return Op(f"Add {arn} to the Resource list of {policy}", [
        _step("IAM", ["IAM", "Access management", "Roles"], "Open the role, then the permissions policy", role),
        _step("IAM", ["IAM", "Access management", "Roles", role, policy], "Choose Edit, then the JSON tab", role),
        _step("IAM", ["IAM", "Access management", "Roles", role, policy, "Edit"], "Add the object-level ARN to Resource, Save changes", role, "Resource", arn)],
        f"aws iam put-role-policy --role-name {role} --policy-name {policy} --policy-document file://{policy}.json",
        f'# in the aws_iam_role_policy document, add "{arn}" to the statement Resource list',
        apply, {"role": role, "arn": arn})


def policy_action_add(a: dict, role: str, policy: str, action: str) -> Op:
    def apply(acct: dict) -> None:
        for st in acct["roles"][role]["policies"][policy]["Statement"]:
            if st["Effect"] == "Allow":
                st["Action"] = [*st["Action"], action]
    return Op(f"Add {action} to {policy}", [
        _step("IAM", ["IAM", "Access management", "Roles"], "Open the role, then the permissions policy", role),
        _step("IAM", ["IAM", "Access management", "Roles", role, policy, "Edit"], "Add the action to the statement, Save changes", role, "Action", action)],
        f"aws iam put-role-policy --role-name {role} --policy-name {policy} --policy-document file://{policy}.json",
        f'# in the aws_iam_role_policy document, add "{action}" to the statement Action list',
        apply, {"role": role, "action": action})


def boundary_action_add(a: dict, role: str, action: str) -> Op:
    return Op(f"Add {action} to the permissions boundary of {role}", [
        _step("IAM", ["IAM", "Access management", "Roles"], "Open the role, Permissions tab, Permissions boundary", role),
        _step("IAM", ["IAM", "Access management", "Roles", role, "Permissions boundary"], "Change the boundary to a policy that includes the action", role, "Action", action)],
        f"aws iam put-role-permissions-boundary --role-name {role} --permissions-boundary <arn-of-updated-policy>",
        f'resource "aws_iam_role" "app" {{\n  name                 = "{role}"\n  permissions_boundary = aws_iam_policy.boundary_v2.arn\n}}',
        lambda acct: acct["roles"][role]["boundary"]["Statement"][0]["Action"].append(action), {"role": role})


def bucket_policy_vpce(a: dict, bucket: str, old: str, new: str) -> Op:
    def apply(acct: dict) -> None:
        for st in acct["buckets"][bucket]["policy"]["Statement"]:
            st["Condition"]["StringNotEquals"]["aws:SourceVpce"] = new
    return Op(f"Replace {old} with {new} in the bucket policy", [
        _step("S3", ["S3", "General purpose buckets", bucket, "Permissions"], "Scroll to Bucket policy, choose Edit", bucket),
        _step("S3", ["S3", "General purpose buckets", bucket, "Permissions", "Bucket policy"], "Change aws:SourceVpce to the current endpoint id, Save changes", bucket, "aws:SourceVpce", new)],
        f"aws s3api put-bucket-policy --bucket {bucket} --policy file://policy.json",
        f'# in aws_s3_bucket_policy for {bucket}: aws:SourceVpce = "{new}"',
        apply, {"bucket": bucket, "old": old, "new": new})


def endpoint_associate(a: dict, vpce: str, rtb: str) -> Op:
    return Op(f"Associate {rtb} with endpoint {vpce}", [
        _step("VPC", ["VPC", "Virtual private cloud", "Endpoints"], "Select the S3 gateway endpoint, Route tables tab, Manage route tables", vpce),
        _step("VPC", ["VPC", "Virtual private cloud", "Endpoints", vpce, "Manage route tables"], "Tick the private route table, Modify route tables", rtb, "Route tables", rtb)],
        f"aws ec2 modify-vpc-endpoint --vpc-endpoint-id {vpce} --add-route-table-ids {rtb}",
        f'resource "aws_vpc_endpoint_route_table_association" "s3" {{\n  vpc_endpoint_id = "{vpce}"\n  route_table_id  = "{rtb}"\n}}',
        lambda acct: acct["endpoints"][vpce]["route_tables"].append(rtb), {"endpoint": vpce, "route_table": rtb})


def endpoint_policy_add(a: dict, vpce: str, bucket: str) -> Op:
    arn = f"arn:aws:s3:::{bucket}"

    def apply(acct: dict) -> None:
        acct["endpoints"][vpce]["policy"]["Statement"][0]["Resource"] += [arn, arn + "/*"]
    return Op(f"Add {bucket} to the endpoint policy of {vpce}", [
        _step("VPC", ["VPC", "Virtual private cloud", "Endpoints"], "Select the endpoint, Policy tab, Edit policy", vpce),
        _step("VPC", ["VPC", "Virtual private cloud", "Endpoints", vpce, "Edit policy"], "Choose Custom, add the bucket and object ARNs to Resource, Save", vpce, "Resource", arn)],
        f"aws ec2 modify-vpc-endpoint --vpc-endpoint-id {vpce} --policy-document file://endpoint-policy.json",
        f'# in aws_vpc_endpoint.s3 policy: add "{arn}" and "{arn}/*"',
        apply, {"endpoint": vpce, "bucket": bucket})


def endpoint_create(a: dict, vpc: str, rtb: str) -> Op:
    def apply(acct: dict) -> None:
        acct["endpoints"]["vpce-new00001"] = {"vpc": vpc, "service": "s3", "type": "Gateway", "route_tables": [rtb], "policy": None}
    return Op(f"Create an S3 gateway endpoint in {vpc} for {rtb}", [
        _step("VPC", ["VPC", "Virtual private cloud", "Endpoints"], "Choose Create endpoint", vpc),
        _step("VPC", ["VPC", "Virtual private cloud", "Endpoints", "Create endpoint"], "Service: com.amazonaws.us-east-1.s3, type Gateway; pick the VPC and the private route table, Create endpoint", rtb, "Route tables", rtb)],
        f"aws ec2 create-vpc-endpoint --vpc-id {vpc} --service-name com.amazonaws.us-east-1.s3 --route-table-ids {rtb}",
        f'resource "aws_vpc_endpoint" "s3" {{\n  vpc_id            = "{vpc}"\n  service_name      = "com.amazonaws.us-east-1.s3"\n  route_table_ids   = ["{rtb}"]\n}}',
        apply, {"vpc": vpc, "route_table": rtb})


def bpa_set(a: dict, bucket: str, keys: list[str]) -> Op:
    return Op(f"Turn on Block Public Access: {', '.join(keys)}", [
        _step("S3", ["S3", "General purpose buckets", bucket, "Permissions"], "Under Block public access (bucket settings), choose Edit", bucket),
        _step("S3", ["S3", "General purpose buckets", bucket, "Permissions", "Block public access"], "Tick " + ("Block all public access" if len(keys) == 4 else "the missing setting") + ", Save changes, confirm", bucket, "Settings", ", ".join(keys))],
        f"aws s3api put-public-access-block --bucket {bucket} --public-access-block-configuration " + ",".join(f"{k.title().replace('_', '')}=true" for k in keys),
        f'resource "aws_s3_bucket_public_access_block" "this" {{\n  bucket = "{bucket}"\n' + "".join(f"  {k} = true\n" for k in keys) + "}",
        lambda acct: acct["buckets"][bucket]["bpa"].update({k: True for k in keys}), {"bucket": bucket})


def acl_private(a: dict, bucket: str) -> Op:
    return Op(f"Set the ACL of {bucket} back to private", [
        _step("S3", ["S3", "General purpose buckets", bucket, "Permissions"], "Under Access control list (ACL), choose Edit", bucket),
        _step("S3", ["S3", "General purpose buckets", bucket, "Permissions", "ACL"], "Clear Everyone (public access) > List and Read, Save changes", bucket, "Everyone", "no permissions")],
        f"aws s3api put-bucket-acl --bucket {bucket} --acl private",
        f'resource "aws_s3_bucket_acl" "this" {{\n  bucket = "{bucket}"\n  acl    = "private"\n}}',
        lambda acct: acct["buckets"][bucket].update(acl="private"), {"bucket": bucket})


ALL_BPA = ["block_public_acls", "ignore_public_acls", "block_public_policy", "restrict_public_buckets"]


def plan(a: dict, t: dict, cause: str) -> list[Op]:
    """The remedy for one failed check. Each is the smallest change that makes the check pass."""
    if "instance" in t:
        inst = a["instances"][t["instance"]]
        sub = a["subnets"][inst["subnet"]]
    if cause == "no_public_ip":
        return [assign_eip(a, t["instance"])]
    if cause == "no_igw_route":
        return [add_route(a, sub["route_table"], next(k for k, v in a["igw"].items() if v["vpc"] == sub["vpc"]))]
    if cause == "nacl_deny":
        r = next(x for x in a["nacls"][sub["nacl"]]["rules"] if x["action"] == "deny" and not x["egress"])
        return [nacl_delete_rule(a, sub["nacl"], r["num"])]
    if cause in ("sg_wrong_cidr", "sg_no_ingress"):
        return [sg_add_ingress(a, inst["sgs"][0], t["port"], t["src"])]
    if cause == "sg_egress_blocked":
        return [sg_add_egress(a, inst["sgs"][0], 443)]
    if cause == "policy_missing_object_arn":
        pol = next(iter(a["roles"][t["role"]]["policies"]))
        return [policy_resource_add(a, t["role"], pol, f"arn:aws:s3:::{t['bucket']}/*")]
    if cause == "wrong_action":
        pol = next(iter(a["roles"][t["role"]]["policies"]))
        return [policy_action_add(a, t["role"], pol, t["action"])]
    if cause == "boundary_blocks":
        return [boundary_action_add(a, t["role"], t["action"])]
    if cause == "stale_vpce_deny":
        now = next(k for k, e in a["endpoints"].items() if e["service"] == "s3" and sub["route_table"] in e["route_tables"])
        old = a["buckets"][t["bucket"]]["policy"]["Statement"][0]["Condition"]["StringNotEquals"]["aws:SourceVpce"]
        return [bucket_policy_vpce(a, t["bucket"], old, now)]
    if cause == "endpoint_not_associated":
        return [endpoint_associate(a, next(k for k, e in a["endpoints"].items() if e["vpc"] == sub["vpc"]), sub["route_table"])]
    if cause == "endpoint_policy_restrictive":
        return [endpoint_policy_add(a, next(k for k, e in a["endpoints"].items() if e["vpc"] == sub["vpc"]), t["bucket"])]
    if cause == "no_endpoint_no_nat":
        return [endpoint_create(a, sub["vpc"], sub["route_table"])]
    if cause == "policy_public_bpa_off":
        return [bpa_set(a, t["bucket"], ALL_BPA)]
    if cause == "acl_public_bpa_off":
        return [acl_private(a, t["bucket"]), bpa_set(a, t["bucket"], ALL_BPA)]
    if cause == "partial_bpa":
        return [bpa_set(a, t["bucket"], ["restrict_public_buckets"])]
    raise KeyError(cause)


LESSONS = {
    "no_public_ip": ("An instance in a public subnet still needs a public address; the route table alone does not give it one.", "Do not move the instance to a new subnet to work around it."),
    "no_igw_route": ("A subnet is public only because its route table has a default route to an internet gateway.", "Do not open the security group wider; the packets never reach it."),
    "nacl_deny": ("Network ACL rules run in number order and the first match wins, so a low-numbered deny beats every later allow.", "Do not add a higher-numbered allow; it is never reached."),
    "sg_wrong_cidr": ("A security group that has an SSH rule is not enough: the source range must contain your address.", "Do not open SSH to 0.0.0.0/0; add your single address."),
    "sg_no_ingress": ("Security groups deny inbound traffic until a rule allows it.", "Do not open SSH to 0.0.0.0/0; add your single address."),
    "policy_missing_object_arn": ("In an S3 policy the bucket ARN covers bucket actions and the /* ARN covers objects; GetObject needs the second.", "Do not widen Resource to * to make the error go away."),
    "wrong_action": ("The statement names the right bucket but not the action the application calls.", "Do not attach a managed s3:* policy."),
    "boundary_blocks": ("A permission boundary is a ceiling: the role gets only what both the boundary and its policy allow.", "Do not delete the boundary; widen it by the one action."),
    "stale_vpce_deny": ("A Deny that compares aws:SourceVpce to an endpoint id breaks silently when the endpoint is recreated.", "Do not remove the Deny; point it at the current endpoint."),
    "endpoint_not_associated": ("A gateway endpoint works through routes; a route table that is not associated with it gets none.", "Do not add a NAT gateway for S3 traffic; the endpoint is free."),
    "endpoint_policy_restrictive": ("An endpoint policy narrows what can pass through the endpoint, whatever the role allows.", "Do not replace it with a full-access policy."),
    "sg_egress_blocked": ("Outbound rules matter too: a group that allows only tcp/80 blocks HTTPS to S3.", "Do not allow all outbound traffic."),
    "no_endpoint_no_nat": ("A private subnet has no path to S3 until it gets a gateway endpoint or a NAT route; the endpoint has no hourly or data charge.", "Do not put the instance in a public subnet."),
    "policy_public_bpa_off": ("Block Public Access is the account-wide guard: with it off, one broad policy statement exposes the bucket.", "Do not rely on removing the statement alone."),
    "acl_public_bpa_off": ("A public-read ACL plus Block Public Access off exposes every object.", "Do not leave Block Public Access off for the whole bucket."),
    "partial_bpa": ("Three of four Block Public Access settings are on; the fourth one is the one that neutralises a public policy.", "Do not assume a partly enabled guard protects the bucket."),
}
