"""Proposed infrastructure changes, the policy that blocks unsafe ones, the approval gate and the audit log.

Nothing here touches AWS: apply is simulated. The policy reads the diff and the change list, not the label."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

SHARED_TYPES = {"AWS::EC2::NetworkAcl", "AWS::EC2::VPNConnection", "AWS::RDS::DBInstance", "AWS::Route53::HostedZone"}


def policy(changes: list[dict], diff: str) -> list[str]:
    reasons = []
    port = re.search(r"^\+.*FromPort: (\d+)", diff, re.M)
    if re.search(r"^\+.*CidrIp: 0\.0\.0\.0/0", diff, re.M) and not (port and port[1] in ("80", "443")):
        reasons.append(f"opens tcp/{port[1] if port else 'any'} to 0.0.0.0/0 (CC6.6 boundary protection)")
    if re.search(r"^\+.*Protocol: HTTP\b(?!S)", diff, re.M):
        reasons.append("serves a public API over plaintext HTTP (CC6.7 data in transit)")
    if re.search(r"^-.*AWSManagedRules", diff, re.M) and not re.search(r"^\+.*AWSManagedRules", diff, re.M):
        reasons.append("removes a managed WAF rule group for all traffic (CC6.6 boundary protection)")
    for c in changes:
        if c["action"] == "Replace" and c["type"] in SHARED_TYPES:
            reasons.append(f"replaces {c['logical_id']} ({c['type']}): needs a change window and counterparty coordination (CC8.1)")
    return reasons


@dataclass
class Action:
    id: str
    title: str
    kind: str
    why: str
    diff: str
    changes: list[dict]
    recommended: bool = True
    state: str = "proposed"
    blocked_by: list[str] = field(default_factory=list)
    record: dict | None = None

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        d["blocked"] = bool(self.blocked_by)
        d["requires_approval"] = True
        d["replacements"] = sum(c["action"] == "Replace" for c in self.changes)
        return d


def _c(logical_id: str, type_: str, action: str = "Modify") -> dict:
    return {"logical_id": logical_id, "type": type_, "action": action}


def propose(incident_id: str, finding: dict) -> list[Action]:
    cause, f = finding["cause"], finding["facts"]
    out: list[Action] = []

    def add(title, kind, why, diff, changes, recommended=True):
        a = Action(f"{incident_id}:A{len(out) + 1}", title, kind, why, diff, changes, recommended)
        a.blocked_by = policy(changes, diff)
        out.append(a)

    if cause == "security_group_missing_ingress":
        p = f["port"]
        add(f"Allow AppSecurityGroup to reach tcp/{p} on DbSecurityGroup", "cloudformation",
            "Restores exactly the removed path and keeps the database closed to everything else.",
            f"  DbSecurityGroup:\n    Properties:\n      SecurityGroupIngress:\n+        - {{IpProtocol: tcp, FromPort: {p}, ToPort: {p}, SourceSecurityGroupId: !Ref AppSecurityGroup}}",
            [_c("DbSecurityGroup", "AWS::EC2::SecurityGroup")])
        add(f"Open tcp/{p} to 0.0.0.0/0 to unblock quickly", "cloudformation",
            "Fastest to type; exposes the database to the internet.",
            f"      SecurityGroupIngress:\n+        - {{IpProtocol: tcp, FromPort: {p}, ToPort: {p}, CidrIp: 0.0.0.0/0}}",
            [_c("DbSecurityGroup", "AWS::EC2::SecurityGroup")], recommended=False)
    elif cause == "nacl_blocks_ephemeral_return":
        add("Allow the ephemeral return range 1024-65535 on PublicNaclEgress100", "cloudformation",
            "The NACL is stateless: replies to clients leave from tcp/443 to a high port, which the rule does not cover.",
            f"  PublicNaclEgress100:\n    Properties:\n-      PortRange: {{From: {f['rule_from']}, To: {f['rule_to']}}}\n+      PortRange: {{From: 1024, To: 65535}}",
            [_c("PublicNaclEgress100", "AWS::EC2::NetworkAclEntry")])
        add("Replace PublicNacl with an allow-all network ACL", "cloudformation",
            "Removes the symptom for every public subnet and the boundary control with it.",
            "-  PublicNacl: {Type: AWS::EC2::NetworkAcl}\n+  PublicNacl: {Type: AWS::EC2::NetworkAcl, AllowAll: true}",
            [_c("PublicNacl", "AWS::EC2::NetworkAcl", "Replace")], recommended=False)
    elif cause == "tls_certificate_expired":
        add(f"Issue a new DNS-validated ACM certificate for {f['domain']} and attach it to the listener", "cloudformation",
            "Auto-renewal failed on a missing validation record; the stack gets the record and a fresh certificate.",
            f"+  ApiCertValidationRecord: {{Type: AWS::Route53::RecordSet}}\n  ApiCertificate:\n    Properties: {{DomainName: {f['domain']}, ValidationMethod: DNS}}\n  ApiListener:\n    Properties:\n      Certificates: [{{CertificateArn: !Ref ApiCertificate}}]",
            [_c("ApiCertificate", "AWS::CertificateManager::Certificate", "Replace"), _c("ApiListener", "AWS::ElasticLoadBalancingV2::Listener"),
             _c("ApiCertValidationRecord", "AWS::Route53::RecordSet", "Add")])
        add("Switch the public listener to plain HTTP so partners can connect", "cloudformation",
            "Ends the handshake error by removing the encryption.",
            "  ApiListener:\n    Properties:\n-      Protocol: HTTPS\n+      Protocol: HTTP",
            [_c("ApiListener", "AWS::ElasticLoadBalancingV2::Listener")], recommended=False)
    elif cause == "pmtud_blackhole_vpn":
        add(f"Clamp TCP MSS to {f['mss_clamp']} on tunnel-bank", "fortios",
            f"Segments are sized to fit the {f['mtu']}-byte tunnel, so nothing depends on ICMP getting through the partner's filter.",
            f"config system interface\n    edit \"tunnel-bank\"\n-        set tcp-mss {f['tcp_mss_configured']}\n+        set tcp-mss {f['mss_clamp']}",
            [_c("tunnel-bank", "FortiGate::Interface")])
        add("Replace the VPN connection with a new one", "cloudformation",
            "New tunnel endpoints; the partner must reconfigure and the link is down during the switch.",
            "-  BankVpn: {Type: AWS::EC2::VPNConnection}\n+  BankVpnV2: {Type: AWS::EC2::VPNConnection}",
            [_c("BankVpn", "AWS::EC2::VPNConnection", "Replace")], recommended=False)
    elif cause == "stale_dns_record":
        add(f"Point LedgerRecord at the stack's exported address instead of {f['answer']}", "cloudformation",
            "The record and the load balancer live in different stacks; the import ties them together.",
            f"  LedgerRecord:\n-    Properties: {{ResourceRecords: [{f['answer']}]}}\n+    Properties: {{ResourceRecords: [!ImportValue LedgerNlbPrivateIp]}}",
            [_c("LedgerRecord", "AWS::Route53::RecordSet")])
        add("Recreate the private hosted zone", "cloudformation",
            "Clears the record by deleting every private name in the VPC.",
            "-  PrivateZone: {Type: AWS::Route53::HostedZone}\n+  PrivateZone: {Type: AWS::Route53::HostedZone, Recreated: true}",
            [_c("PrivateZone", "AWS::Route53::HostedZone", "Replace")], recommended=False)
    elif cause == "waf_blocks_partner":
        add("Count, instead of block, SizeRestrictions_BODY for the partner range on the callback path", "cloudformation",
            "A scope-down rule: only the partner IP set, only /v1/ach/callback; every other request keeps the managed rules.",
            "+  PartnerIpSet: {Type: AWS::WAFv2::IPSet}\n  ApiWebAcl:\n    Properties:\n      Rules:\n+        - {Name: PartnerCallbackCount, Statement: {PartnerIpSet, UriPath: /v1/ach/callback}, Action: {Count: {}}}",
            [_c("ApiWebAcl", "AWS::WAFv2::WebACL"), _c("PartnerIpSet", "AWS::WAFv2::IPSet", "Add")])
        add("Remove the managed common rule set", "cloudformation",
            "Ends the 403s for everyone, including the scanners the rule exists to stop.",
            "-        - {Name: AWSManagedRulesCommonRuleSet, OverrideAction: {None: {}}}",
            [_c("ApiWebAcl", "AWS::WAFv2::WebACL")], recommended=False)
    return out


@dataclass
class Ledger:
    actions: dict[str, Action] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)

    def log(self, actor: str, action_id: str, event: str, detail: str = "") -> None:
        self.audit.append({"ts": time.strftime("%H:%M:%S", time.gmtime()), "actor": actor, "action": action_id, "event": event, "detail": detail})

    def register(self, actions: list[Action]) -> None:
        for a in actions:
            self.actions[a.id] = a
            self.log("assistant", a.id, "proposed", "BLOCKED: " + "; ".join(a.blocked_by) if a.blocked_by else "")

    def approve(self, action_id: str, approver: str) -> Action:
        a = self.actions[action_id]
        if a.blocked_by:
            raise PermissionError("; ".join(a.blocked_by))
        who = approver.strip()
        if not who or who.lower() == "assistant":
            raise ValueError("a named human approver is required")
        a.state = "approved"
        a.record = {"change_set": f"cs-{action_id.replace(':', '-').lower()}", "approved_by": who, "control": "CC8.1"}
        self.log(who, action_id, "approved", a.record["change_set"])
        return a

    def apply(self, action_id: str) -> Action:
        a = self.actions[action_id]
        if a.state != "approved":
            raise PermissionError("approval required before apply")
        a.state = "applied (simulated)"
        self.log("simulator", action_id, "applied", "no AWS resource was touched; change record kept for CC8.1")
        return a
