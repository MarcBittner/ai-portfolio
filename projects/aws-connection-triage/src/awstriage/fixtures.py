"""Synthetic evidence for a payments platform on AWS: VPC flow logs, ALB access log, a packet capture
summary, Route 53 resolver log, WAF log, a CloudFormation excerpt, the FortiGate tunnel config and the
certificate record.

A generator injects exactly one known fault (or none) and returns the raw text an engineer would pull.
``truth`` records the injection; the analyser never reads it and the eval scores against it.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

KINDS = ["sg_ingress", "nacl_ephemeral", "tls_expired", "vpn_mtu", "dns_stale", "waf_partner", "healthy"]
TITLES = {
    "sg_ingress": "Ledger writes time out after last night's deploy",
    "nacl_ephemeral": "Public API accepts connections but clients hang",
    "tls_expired": "Partner reports TLS errors on the public API",
    "vpn_mtu": "Bank statement downloads stall at the same byte offset",
    "dns_stale": "Ledger service unreachable after the NLB replacement",
    "waf_partner": "Partner callbacks get 403 from the edge",
    "healthy": "One user reports intermittent slowness",
}
SYMPTOM_KIND = {"sg_ingress": "timeout", "nacl_ephemeral": "timeout", "tls_expired": "tls", "vpn_mtu": "stall",
                "dns_stale": "timeout", "waf_partner": "http403", "healthy": "slow"}
SOURCES = ["symptom", "flow_logs", "alb_log", "pcap", "dns_log", "waf_log", "template", "edge_config", "certs"]

NOW = "2026-12-07 14:30:00Z"
DB_PORTS = [(5432, "postgres"), (3306, "mysql"), (1433, "sqlserver")]
DOMAIN = "api.payhub.example"
LEDGER_NAME = "ledger.pay.internal"
SCANNERS = ["203.0.113.7", "203.0.113.88", "198.18.4.21", "192.0.2.150"]


@dataclass
class Incident:
    id: str
    kind: str
    seed: int
    title: str
    sources: dict[str, str]
    truth: dict = field(default_factory=dict)

    @property
    def symptom_kind(self) -> str:
        return SYMPTOM_KIND[self.kind]

    def lines(self, source: str) -> list[str]:
        return self.sources.get(source, "").split("\n") if self.sources.get(source) else []


def _flow(eni: str, src: str, dst: str, sp: int, dp: int, action: str, t: int, pkts: int = 6) -> str:
    return f"2 123456789012 {eni} {src} {dst} {sp} {dp} 6 {pkts} {pkts * 380} {1_796_000_000 + t} {1_796_000_000 + t + 55} {action} OK"


def _pkt(n: int, t: float, src: str, dst: str, proto: str, ln: int, info: str) -> str:
    return f"{n:>4} {t:8.3f}  {src} -> {dst}  {proto:<7} {ln:>5}  {info}"


def build(kind: str, seed: int) -> Incident:
    r = random.Random(f"{kind}:{seed}")
    port, engine = DB_PORTS[seed % 3]
    app_ips = [f"10.20.1.{r.randint(10, 60)}", f"10.20.1.{r.randint(61, 120)}"]
    db_ip = f"10.20.2.{r.randint(10, 60)}"
    nlb_new, nlb_old = f"10.20.2.{r.randint(100, 140)}", f"10.20.2.{r.randint(150, 200)}"
    pub_eni, app_eni, db_eni = (f"eni-0{r.getrandbits(32):08x}" for _ in range(3))
    partner = f"198.51.100.{r.randint(1, 14)}"
    bank = f"172.31.{r.randint(8, 40)}.{r.randint(10, 90)}"
    client = f"100.64.{r.randint(1, 200)}.{r.randint(1, 200)}"
    mtu = r.choice([1380, 1400, 1406, 1414, 1420])
    days_old = r.randint(2, 19)
    truth: dict = {"cause": "healthy", "resource": "", "locator": "", "owner": "none"}
    t = 0

    flow: list[str] = []
    pcap: list[str] = []
    alb: list[str] = []
    dns: list[str] = []
    waf: list[str] = []

    for i in range(8):
        flow.append(_flow(app_eni, app_ips[i % 2], db_ip, 40000 + r.randint(0, 9000), port, "ACCEPT", t := t + 7))
    for _ in range(6):
        flow.append(_flow(pub_eni, client, "10.20.0.5", 50000 + r.randint(0, 9000), 443, "ACCEPT", t := t + 5))
        flow.append(_flow(pub_eni, "10.20.0.5", client, 443, 50000 + r.randint(0, 9000), "ACCEPT", t := t + 1))
    for s in r.sample(SCANNERS, 2):
        flow.append(_flow(pub_eni, s, "10.20.0.5", r.randint(30000, 60000), r.choice([22, 23, 3389]), "REJECT", t := t + 9, 1))

    for i in range(6):
        alb.append(f"2026-12-07T14:{10 + i}:0{i}Z app/payhub/9f2c {client}:{50100 + i} 10.20.1.{20 + i}:8443 0.002 0.041 0.000 200 200 TLSv1.3 TLS_AES_128_GCM_SHA256 - \"GET https://{DOMAIN}:443/v1/balances HTTP/2.0\"")
    alb.append(f"2026-12-07T14:19:41Z app/payhub/9f2c {SCANNERS[0]}:41022 - -1 -1 -1 - - TLSv1 ECDHE-RSA-AES128-SHA - \"- - -\" error_reason=ssl_handshake_failure:unsupported_protocol")

    ns = nlb_new
    dns.append("14:11:02 10.20.1.4 api.payhub.example. A NOERROR 10.20.0.5 ttl=60")
    dns.append("14:11:09 10.20.1.4 ledger-api.pay.internal. A NXDOMAIN - (typo, one-off)")

    waf += [f"14:1{i}:00Z ALLOW {client} POST /v1/payments rule=Default len=412" for i in range(4)]
    waf.append(f"14:15:12Z BLOCK {SCANNERS[1]} GET /v1/../../etc/passwd rule=CrossSiteScripting_URIPATH len=120")
    waf.append(f"14:16:40Z COUNT {SCANNERS[2]} GET /admin rule=BotControl len=0")

    pcap += [
        _pkt(1, 0.000, client, "10.20.0.5", "TCP", 74, "[SYN] Seq=0 MSS=1460"),
        _pkt(2, 0.001, "10.20.0.5", client, "TCP", 74, "[SYN, ACK] Seq=0 Ack=1 MSS=1460"),
        _pkt(3, 0.002, client, "10.20.0.5", "TCP", 66, "[ACK] Seq=1 Ack=1"),
        _pkt(4, 0.003, client, "10.20.0.5", "TLSv1.3", 571, "Client Hello (SNI=api.payhub.example)"),
        _pkt(5, 0.044, "10.20.0.5", client, "TLSv1.3", 1514, "Server Hello, Change Cipher Spec, Application Data"),
        _pkt(6, 0.045, client, "10.20.0.5", "TCP", 66, "[ACK] Seq=506 Ack=1449"),
    ]

    sg_app = f"        - {{IpProtocol: tcp, FromPort: {port}, ToPort: {port}, SourceSecurityGroupId: !Ref AppSecurityGroup}}"
    nacl_to = 65535
    nacl_from = 1024
    cert_not_after = "2027-01-" + f"{r.randint(10, 28):02d}"
    cert_status = "ISSUED"
    cert_renewal = "PENDING_AUTO_RENEWAL"
    record_ip = ns
    vpn_mtu_line = f"        set mtu {mtu}"
    mss_line = "        set tcp-mss 0"

    if kind == "sg_ingress":
        sg_app = "        - {IpProtocol: tcp, FromPort: 5439, ToPort: 5439, SourceSecurityGroupId: !Ref ReportingSecurityGroup}"
        flow = [x for x in flow if f" {port} 6 " not in x]
        for i in range(r.randint(14, 30)):
            flow.append(_flow(app_eni, app_ips[i % 2], db_ip, 40000 + r.randint(0, 9000), port, "REJECT", t := t + 3, 1))
        for i in range(4):
            pcap.append(_pkt(7 + i, 1.0 + 2 ** i, app_ips[0], db_ip, "TCP", 74, ("[TCP Retransmission] " if i else "") + "[SYN] Seq=0"))
        truth.update(cause="security_group_missing_ingress", resource="DbSecurityGroup", locator=f"tcp/{port}", owner="platform")
    elif kind == "nacl_ephemeral":
        nacl_from = nacl_to = 443
        flow = [x for x in flow if " 443 " not in x or pub_eni not in x]
        for i in range(r.randint(12, 26)):
            flow.append(_flow(pub_eni, client, "10.20.0.5", 50000 + i, 443, "ACCEPT", t := t + 3, 1))
            flow.append(_flow(pub_eni, "10.20.0.5", client, 443, 50000 + i, "REJECT", t := t + 1, 1))
        for i in range(4):
            pcap.append(_pkt(7 + 2 * i, 2.0 + i, client, "10.20.0.5", "TCP", 74, ("[TCP Retransmission] " if i else "") + "[SYN] Seq=0"))
            pcap.append(_pkt(8 + 2 * i, 2.001 + i, "10.20.0.5", client, "TCP", 74, "[SYN, ACK] Seq=0 Ack=1 (no ACK from client)"))
        truth.update(cause="nacl_blocks_ephemeral_return", resource="PublicNaclEgress100", locator=pub_eni, owner="platform")
    elif kind == "tls_expired":
        cert_not_after = f"2026-12-{7 - days_old % 6 - 1:02d}"
        cert_status = "EXPIRED"
        cert_renewal = "FAILED (DNS validation record missing)"
        alb = alb[:1]
        for i in range(r.randint(8, 18)):
            alb.append(f"2026-12-07T14:2{i % 10}:1{i % 10}Z app/payhub/9f2c {partner}:{44000 + i} - -1 -1 -1 - - TLSv1.2 ECDHE-RSA-AES128-GCM-SHA256 - \"- - -\" error_reason=ssl_handshake_failure:certificate_expired")
        pcap = pcap[:3] + [
            _pkt(4, 0.003, partner, "10.20.0.5", "TLSv1.2", 571, "Client Hello (SNI=api.payhub.example)"),
            _pkt(5, 0.044, "10.20.0.5", partner, "TLSv1.2", 1514, "Server Hello, Certificate, Server Hello Done"),
            _pkt(6, 0.047, partner, "10.20.0.5", "TLSv1.2", 73, "Alert (Level: Fatal, Description: Certificate Expired)"),
        ]
        truth.update(cause="tls_certificate_expired", resource="ApiCertificate", locator=DOMAIN, owner="platform")
    elif kind == "vpn_mtu":
        pcap = [
            _pkt(1, 0.000, app_ips[0], bank, "TCP", 74, "[SYN] Seq=0 MSS=1460"),
            _pkt(2, 0.031, bank, app_ips[0], "TCP", 74, "[SYN, ACK] Seq=0 Ack=1 MSS=1460"),
            _pkt(3, 0.032, app_ips[0], bank, "TCP", 66, "[ACK] Seq=1 Ack=1"),
            _pkt(4, 0.033, app_ips[0], bank, "HTTP", 306, "GET /statements/2026-11.csv"),
            _pkt(5, 0.071, bank, app_ips[0], "TCP", 66 + 612, "[PSH, ACK] Seq=1 Ack=241 Len=612 (response headers)"),
        ]
        n = 6
        tm = 0.08
        seg = 1448
        for i in range(r.randint(6, 12)):
            pcap.append(_pkt(n, tm, bank, app_ips[0], "TCP", seg + 66, f"[TCP Retransmission] Seq=613 Ack=241 Len={seg} DF"))
            n += 1
            tm += 0.2 * 2 ** min(i, 5)
            if i < 2:
                pcap.append(_pkt(n, tm - 0.0005, "10.20.0.2", bank, "ICMP", 590, f"Destination unreachable (Fragmentation needed and DF set) next-hop MTU={mtu}"))
                n += 1
        truth.update(cause="pmtud_blackhole_vpn", resource="BankVpn", locator=f"mtu {mtu}", owner="partner")
    elif kind == "dns_stale":
        record_ip = nlb_old
        dns.append(f"14:12:31 10.20.1.4 {LEDGER_NAME}. A NOERROR {nlb_old} ttl=300")
        dns.append(f"14:12:44 10.20.1.5 {LEDGER_NAME}. A NOERROR {nlb_old} ttl=300")
        flow = [x for x in flow if f" {port} 6 " not in x]
        for i in range(10):
            flow.append(_flow(app_eni, app_ips[i % 2], nlb_old, 40000 + r.randint(0, 9000), 8443, "ACCEPT", t := t + 4, 1))
        for i in range(4):
            pcap.append(_pkt(7 + i, 1.0 + 2 ** i, app_ips[0], nlb_old, "TCP", 74, ("[TCP Retransmission] " if i else "") + "[SYN] Seq=0"))
        truth.update(cause="stale_dns_record", resource="LedgerRecord", locator=nlb_old, owner="platform")
    elif kind == "waf_partner":
        for i in range(r.randint(8, 20)):
            waf.append(f"14:2{i % 10}:{10 + i}Z BLOCK {partner} POST /v1/ach/callback rule=SizeRestrictions_BODY len={r.randint(9000, 40000)}")
        waf.append(f"14:21:05Z ALLOW {partner} GET /v1/ach/status rule=Default len=0")
        truth.update(cause="waf_blocks_partner", resource="ApiWebAcl", locator=partner, owner="platform")

    if kind != "dns_stale":
        dns.append(f"14:12:31 10.20.1.4 {LEDGER_NAME}. A NOERROR {ns} ttl=300")
    if kind == "healthy":
        pcap.append(_pkt(7, 0.2, client, "10.20.0.5", "TCP", 1514, "[TCP Retransmission] Seq=3000 Len=1448 (one isolated retransmission)"))
        cert_not_after = "2027-02-" + f"{r.randint(1, 20):02d}"
        flow.append(_flow(app_eni, app_ips[0], db_ip, 40111, port, "REJECT", t + 3, 1))

    template = "\n".join([
        "Parameters:",
        f"  PartnerCidrs: {{Type: CommaDelimitedList, Default: \"{partner.rsplit('.', 1)[0]}.0/28\"}}",
        "Resources:",
        "  AppSecurityGroup: {Type: AWS::EC2::SecurityGroup}",
        "  DbSecurityGroup:",
        "    Type: AWS::EC2::SecurityGroup",
        "    Properties:",
        "      SecurityGroupIngress:",
        "        - {IpProtocol: tcp, FromPort: 22, ToPort: 22, SourceSecurityGroupId: !Ref BastionSecurityGroup}",
        sg_app,
        "  PublicNacl: {Type: AWS::EC2::NetworkAcl}",
        "  PublicNaclEgress100:",
        "    Type: AWS::EC2::NetworkAclEntry",
        f"    Properties: {{NetworkAclId: !Ref PublicNacl, Egress: true, RuleNumber: 100, Protocol: 6, RuleAction: allow, PortRange: {{From: {nacl_from}, To: {nacl_to}}}}}",
        "  ApiCertificate:",
        "    Type: AWS::CertificateManager::Certificate",
        f"    Properties: {{DomainName: {DOMAIN}, ValidationMethod: DNS}}",
        "  LedgerRecord:",
        "    Type: AWS::Route53::RecordSet",
        f"    Properties: {{HostedZoneId: !Ref PrivateZone, Name: {LEDGER_NAME}., Type: A, TTL: 300, ResourceRecords: [{record_ip}]}}",
        "  ApiWebAcl:",
        "    Type: AWS::WAFv2::WebACL",
        "    Properties:",
        "      Rules:",
        "        - {Name: AWSManagedRulesCommonRuleSet, OverrideAction: {None: {}}}",
        "  BankVpn:",
        "    Type: AWS::EC2::VPNConnection",
        "    Properties: {Type: ipsec.1, StaticRoutesOnly: true}",
        "Outputs:",
        f"  LedgerNlbPrivateIp: {{Value: {nlb_new}}}",
    ])
    edge = "\n".join([
        "config system interface",
        '    edit "tunnel-bank"',
        "        set vdom root",
        "        set mtu-override enable",
        vpn_mtu_line,
        mss_line,
        "    next",
        "end",
        "config firewall policy",
        "    edit 12",
        '        set srcintf "tunnel-bank"',
        '        set action accept',
        '        set service "ALL"',
        "    next",
        "end",
    ])
    certs = "\n".join([
        f"DomainName: {DOMAIN}",
        f"Status: {cert_status}",
        f"NotAfter: {cert_not_after}",
        f"RenewalEligibility: {cert_renewal}",
        f"Now: {NOW}",
    ])
    symptom = {
        "sg_ingress": "payments-app cannot reach the ledger database since the 02:00 deploy; requests time out after 30 s.",
        "nacl_ephemeral": "Clients open connections to the public API and then hang; no HTTP response arrives.",
        "tls_expired": "A partner bank's integration fails to connect to the public API with a TLS error.",
        "vpn_mtu": "Statement downloads from the bank over the VPN start, then stall; small requests work.",
        "dns_stale": "payments-app cannot reach the ledger service after its load balancer was replaced.",
        "waf_partner": "Partner callbacks to the ACH endpoint get HTTP 403 from the edge; our own traffic is fine.",
        "healthy": "One user saw intermittent slowness this morning; nothing is alerting.",
    }[kind]
    return Incident(f"{kind}-{seed}", kind, seed, TITLES[kind], {
        "symptom": symptom, "flow_logs": "\n".join(flow), "alb_log": "\n".join(alb), "pcap": "\n".join(pcap),
        "dns_log": "\n".join(dns), "waf_log": "\n".join(waf), "template": template, "edge_config": edge, "certs": certs,
    }, truth)
