"""Reads the JSON of `terraform show -json` into two estates: today and after the plan."""

import functools
import ipaddress
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

SAMPLE = Path(__file__).parent / "sample"
MAX_RESOURCES = 1500

READ = {
    "aws_customer_gateway", "aws_default_route_table", "aws_default_security_group", "aws_ec2_transit_gateway",
    "aws_ec2_transit_gateway_route", "aws_ec2_transit_gateway_route_table", "aws_ec2_transit_gateway_route_table_association",
    "aws_ec2_transit_gateway_route_table_propagation", "aws_ec2_transit_gateway_vpc_attachment", "aws_instance",
    "aws_lambda_function", "aws_lb", "aws_main_route_table_association", "aws_network_acl", "aws_network_acl_association",
    "aws_network_acl_rule", "aws_network_interface", "aws_route", "aws_route53_record", "aws_route53_resolver_rule",
    "aws_route53_resolver_rule_association", "aws_route53_zone", "aws_route53_zone_association", "aws_route_table",
    "aws_route_table_association", "aws_security_group", "aws_security_group_rule", "aws_subnet", "aws_vpc",
    "aws_vpc_peering_connection", "aws_vpc_security_group_egress_rule", "aws_vpc_security_group_ingress_rule",
    "aws_vpn_connection", "azurerm_firewall", "azurerm_firewall_network_rule_collection", "azurerm_firewall_policy",
    "azurerm_firewall_policy_rule_collection_group", "azurerm_ip_group", "azurerm_linux_virtual_machine",
    "azurerm_local_network_gateway", "azurerm_network_interface", "azurerm_network_security_group", "azurerm_network_security_rule", "azurerm_private_dns_a_record",
    "azurerm_private_dns_zone", "azurerm_private_dns_zone_virtual_network_link", "azurerm_private_endpoint",
    "azurerm_public_ip", "azurerm_route", "azurerm_route_table", "azurerm_subnet",
    "azurerm_subnet_network_security_group_association", "azurerm_subnet_route_table_association",
    "azurerm_virtual_network", "azurerm_virtual_network_dns_servers", "azurerm_virtual_network_gateway",
    "azurerm_virtual_network_gateway_connection", "azurerm_virtual_network_peering", "azurerm_windows_virtual_machine",
}  # fmt: skip

# Types that carry or stop traffic between networks and that this check does not follow.
NOT_FOLLOWED = re.compile(
    r"^(aws_(vpn_gateway|ec2_transit_gateway_(peering|connect|policy|prefix)|dx_|networkfirewall|networkmanager|nat_gateway"
    r"|vpc_endpoint|vpc_ipv4_cidr|ec2_managed_prefix|ec2_client_vpn|vpc_dhcp|route53_resolver_firewall|db_instance|rds_)"
    r"|azurerm_(express_route|virtual_hub|virtual_wan|vpn_|point_to_site|nat_gateway|firewall_(nat|application)|route_server"
    r"|route_filter|bastion|network_manager|private_dns_resolver_(forwarding|dns)|lb$|lb_|application_gateway|private_link_service|network_interface_security_group))"
)


# The only attributes the check looks at. Everything else, secrets included, is dropped before anything reads it.
KEYS = set(
    """
    id name tags Name address_space address_prefix address_prefixes cidr_block resource_group_name virtual_network_name
    virtual_network_id subnet subnets delegation private_endpoint_network_policies route_table_id security_group dns_servers
    remote_virtual_network_id allow_virtual_network_access allow_forwarded_traffic allow_gateway_transit use_remote_gateways
    route route_table_name next_hop_type next_hop_in_ip_address bgp_route_propagation_enabled disable_bgp_route_propagation
    subnet_id subnet_ids network_security_group_id network_security_group_name security_rule priority direction access protocol
    source_port_range source_port_ranges destination_port_range destination_port_ranges source_address_prefix
    source_address_prefixes destination_address_prefix destination_address_prefixes source_application_security_group_ids
    destination_application_security_group_ids ip_configuration private_ip_address public_ip_address_id ip_address
    firewall_policy_id base_policy_id azure_firewall_name network_rule_collection application_rule_collection rule action protocols
    source_addresses destination_addresses destination_ports source_ip_groups destination_ip_groups destination_fqdns cidrs
    private_service_connection private_connection_resource_id private_dns_zone_group private_dns_zone_ids
    private_dns_zone_name zone_name records virtual_network_gateway_id local_network_gateway_id gateway_address
    network_interface_ids network_interface_id vpc_id availability_zone main_route_table_id default_route_table_id
    transit_gateway_id vpc_peering_connection_id peer_vpc_id nat_gateway_id gateway_id destination_cidr_block
    transit_gateway_attachment_id transit_gateway_route_table_id association_default_route_table_id
    propagation_default_route_table_id default_route_table_association default_route_table_propagation
    transit_gateway_default_route_table_association transit_gateway_default_route_table_propagation blackhole
    customer_gateway_id enable_bgp bgp_enabled static_routes_only tunnel1_address tunnel2_address ingress egress from_port to_port ip_protocol cidr_ipv4 cidr_blocks
    security_groups source_security_group_id referenced_security_group_id self prefix_list_ids prefix_list_id
    security_group_id security_group_ids vpc_security_group_ids vpc_config private_ip network_acl_id rule_no rule_number
    rule_action type domain_name target_ip ip resolver_rule_id vpc zone_id ttl registration_enabled
    """.split()
)


class PlanError(ValueError):
    """The input cannot be read; the text is shown to the visitor."""


@dataclass
class Res:
    type: str
    address: str
    values: dict


@dataclass
class Plan:
    before: dict[str, Res]
    after: dict[str, Res]
    actions: dict[str, str]
    not_read: list[dict]
    terraform_version: str = ""
    dangling: list[str] = field(default_factory=list)

    @property
    def changed(self) -> list[str]:
        return [a for a, x in self.actions.items() if x != "no-op"]


def load_sample() -> tuple[Plan, list[dict]]:
    return read_plan(sample_plan()), json.loads((SAMPLE / "paths.json").read_text())


@functools.cache
def sample_plan() -> dict:
    return json.loads((SAMPLE / "plan.json").read_text())


def read_plan(doc) -> Plan:
    if not isinstance(doc, dict) or not isinstance(doc.get("resource_changes"), list):
        raise PlanError(
            "This is not a Terraform plan in JSON. Make one with: terraform plan -out=plan.bin, then terraform show -json plan.bin > plan.json"
        )
    changes = doc["resource_changes"]
    if len(changes) > 20000:
        raise PlanError("This plan lists more than 20,000 resources. Check one workspace at a time.")
    before, after, actions, not_read = {}, {}, {}, []
    unknown: dict[str, tuple[dict, dict]] = {}
    for rc in changes:
        if not isinstance(rc, dict) or rc.get("mode", "managed") != "managed":
            continue
        kind, address, change = rc.get("type"), rc.get("address"), rc.get("change")
        if not isinstance(kind, str) or not isinstance(address, str) or not isinstance(change, dict):
            raise PlanError("An entry in resource_changes has no type, address or change.")
        todo = change.get("actions") or ["no-op"]
        action = "replace" if "create" in todo and "delete" in todo else str(todo[0])
        if action == "read":
            continue
        if kind not in READ:
            if action != "no-op" or NOT_FOLLOWED.match(kind):
                not_read.append({"address": address, "type": kind, "action": action, "network": bool(NOT_FOLLOWED.match(kind))})
            continue
        actions[address] = action
        if isinstance(change.get("before"), dict):
            before[address] = Res(kind, address, keep(change["before"]))
        if isinstance(change.get("after"), dict) and action != "delete":
            after[address] = Res(kind, address, keep(change["after"]))
            if isinstance(change.get("after_unknown"), dict):
                unknown[address] = (rc, keep(change["after_unknown"]))
    if len(actions) > MAX_RESOURCES:
        raise PlanError(f"This plan holds {len(actions)} network resources; the limit here is {MAX_RESOURCES}.")
    plan = Plan(before, after, actions, not_read, str(doc.get("terraform_version", "")))
    _name_unknowns(plan, unknown, doc.get("configuration") or {})
    return plan


def keep(v, depth=0):
    """The same value without any attribute the check does not use."""
    if depth > 12:
        return None
    if isinstance(v, dict):
        return {k: keep(x, depth + 1) for k, x in v.items() if k in KEYS}
    return [keep(x, depth + 1) for x in v] if isinstance(v, list) else v


def _name_unknowns(plan: Plan, unknown, configuration):
    """Gives every value Terraform knows only after apply a name of its own, and the same name wherever it is used.

    So a new association finds its new subnet: both hold the text new:azurerm_subnet.x#id.
    """
    root = configuration.get("root_module") or {}
    for address, (_, flags) in unknown.items():
        values = plan.after[address].values
        for key, flag in flags.items():
            if flag is True:
                values[key] = f"new:{address}#{key}"
    for address, (rc, flags) in unknown.items():
        module, resource = _config_of(root, rc)
        if resource is None:
            continue
        for key, flag in flags.items():
            expression = (resource.get("expressions") or {}).get(key)
            if flag and expression is not None:
                values = plan.after[address].values
                values[key] = _fill(values.get(key), flag, expression, plan, module, rc)


def _config_of(root, rc):
    """The configuration entry of a resource and the chain of modules it sits in."""
    chain = [(root, None, "")]
    prefix = ""
    for name, index in re.findall(r"module\.([\w-]+)(\[[^\]]*\])?", rc.get("module_address") or ""):
        call = (chain[-1][0].get("module_calls") or {}).get(name) or {}
        prefix += f"module.{name}{index}."
        chain.append((call.get("module") or {}, call, prefix))
    for r in chain[-1][0].get("resources") or []:
        if r.get("type") == rc.get("type") and r.get("name") == rc.get("name"):
            return chain, r
    return chain, None


def _fill(value, flag, expression, plan, chain, rc):
    if flag is True:
        found = _targets(expression, plan, chain, rc)
        return found[0] if len(found) == 1 else (found or value)
    if isinstance(flag, list):
        value = list(value) if isinstance(value, list) else []
        if isinstance(expression, dict) and "references" in expression:
            found = _targets(expression, plan, chain, rc)
            known = [v for v, f in zip(value, flag, strict=False) if f is not True and v is not None]
            return known + [f for f in found if f not in known]
        parts = expression if isinstance(expression, list) else [expression]
        out = []
        for i, f in enumerate(flag):
            v = value[i] if i < len(value) else None
            e = parts[i] if i < len(parts) else (parts[0] if len(parts) == 1 else None)
            out.append(_fill(v, f, e, plan, chain, rc) if f and e is not None else v)
        return out
    if isinstance(flag, dict) and isinstance(expression, dict):
        value = dict(value or {})
        for k, f in flag.items():
            if f and k in expression:
                value[k] = _fill(value.get(k), f, expression[k], plan, chain, rc)
        return value
    return value


def _targets(expression, plan, chain, rc, depth=0) -> list[str]:
    if depth > 8 or not isinstance(expression, dict):
        return []
    out = []
    refs = [r for r in expression.get("references") or [] if isinstance(r, str)]
    for ref in refs:
        if any(longer != ref and longer.startswith((ref + ".", ref + "[")) for longer in refs):
            continue
        m = re.fullmatch(r"var\.([\w-]+).*", ref)
        if m:
            call = chain[-1][1]
            if call:
                out += _targets((call.get("expressions") or {}).get(m[1]), plan, chain[:-1], rc, depth + 1)
            continue
        m = re.fullmatch(r"module\.([\w-]+)(\[[^\]]*\])?\.([\w-]+).*", ref)
        if m:
            call = (chain[-1][0].get("module_calls") or {}).get(m[1]) or {}
            inner = call.get("module") or {}
            output = (inner.get("outputs") or {}).get(m[3]) or {}
            deeper = [*chain, (inner, call, chain[-1][2] + f"module.{m[1]}{m[2] or ''}.")]
            out += _targets(output.get("expression"), plan, deeper, rc, depth + 1)
            continue
        m = re.fullmatch(r"((?:aws|azurerm)_\w+\.[\w-]+)(\[[^\]]*\])?(?:\.(\w+))?.*", ref)
        if not m:
            continue
        base, index, key = chain[-1][2] + m[1], m[2], m[3] or "id"
        if index:
            hits = [base + index] if base + index in plan.after else []
        elif base in plan.after:
            hits = [base]
        else:
            hits = [a for a in plan.after if a.startswith(base + "[")]
            own = re.search(r"(\[[^\]]*\])$", str(rc.get("address")))
            if len(hits) > 1 and own and base + own[1] in hits:
                hits = [base + own[1]]
        for h in hits:
            v = plan.after[h].values.get(key)
            if isinstance(v, str) and v not in out:
                out.append(v)
    return out


def apply_changes(plan: Plan, changes: dict) -> dict[str, Res]:
    """The estate after the plan, with the reader's edits: {address: {"values": {...}} or {"hold": true}}."""
    after = dict(plan.after)
    if not isinstance(changes, dict) or len(changes) > 200:
        raise PlanError("The edits are not a list this check can read.")
    for address, c in changes.items():
        if not isinstance(c, dict):
            raise PlanError(f"The edit of {address} is not readable.")
        if c.get("hold"):
            if address in plan.before:
                after[address] = plan.before[address]
            else:
                after.pop(address, None)
            continue
        known = plan.after.get(address) or plan.before.get(address)
        kind = known.type if known else c.get("type")
        if kind not in READ or not isinstance(c.get("values"), dict):
            raise PlanError(f"The edit of {address} needs a known resource type and its values.")
        _ranges_ok(address, c["values"])
        old = plan.after.get(address) or plan.before.get(address)
        after[address] = Res(kind, address, {"id": old.values.get("id") if old else f"new:{address}#id", **keep(c["values"])})
    return after


RANGES = {"cidr_block", "destination_cidr_block", "cidr_ipv4", "address_space", "address_prefixes"}


def _ranges_ok(address, v):
    """A mistyped range would otherwise just not count, and the answer would look fine."""
    if isinstance(v, list):
        for x in v:
            _ranges_ok(address, x)
    elif isinstance(v, dict):
        for k, x in v.items():
            if k in RANGES:
                for y in x if isinstance(x, list) else [x]:
                    if y not in (None, "") and net(y) is None:
                        raise PlanError(f"{k} in {address} is {str(y)[:60]!r}, which is not an IPv4 range such as 10.60.96.0/24.")
            else:
                _ranges_ok(address, x)


def net(text) -> ipaddress.IPv4Network | None:
    """An IPv4 prefix, or None for anything else."""
    if not isinstance(text, str) or not text or not text[0].isdigit():
        return None
    return _net(text)


@functools.lru_cache(maxsize=20000)
def _net(text):
    try:
        return ipaddress.IPv4Network(text, strict=False)
    except ValueError:
        return None


@functools.lru_cache(maxsize=20000)
def ip(text) -> ipaddress.IPv4Address | None:
    try:
        return ipaddress.IPv4Address(text)
    except ValueError:
        return None
