from datetime import date, timedelta

from pydantic import BaseModel, Field

from .notice import change_notice

SOURCES = {
    "acm-dns": "ACM, DNS validated",
    "acm-email": "ACM, email validated",
    "imported": "Imported into ACM",
    "server": "Installed on a server",
}


class Cert(BaseModel):
    host: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9.-]+$")
    sans: list[str] = Field(min_length=1, max_length=20)
    source: str = Field(pattern="^(acm-dns|acm-email|imported|server)$")
    days_left: int = Field(ge=-365, le=825)
    served_days_left: int | None = Field(default=None, ge=-365, le=825)
    account: str = Field(default="main", max_length=30)
    attached: str = Field(default="", max_length=60)


def _c(host, sans, source, days, attached, account="main", served=None):
    return Cert(host=host, sans=sans, source=source, days_left=days, served_days_left=served,
                attached=attached, account=account)


INVENTORY = [
    _c("files.example.com", ["files.example.com"], "server", 9, "File transfer server", "main"),
    _c("portal.example.com", ["portal.example.com"], "acm-dns", 301, "Load balancer", "main", served=12),
    _c("api.data.example.com", ["*.example.com"], "imported", 140, "Load balancer"),
    _c("www.example.com", ["www.example.com", "example.com"], "acm-dns", 212, "CloudFront"),
    _c("reports.example.com", ["reports.example.com"], "acm-email", 24, "Load balancer"),
    _c("support.example.com", ["support.example.com"], "imported", -3, "Load balancer", "dmz"),
    _c("download.example.net", ["download.example.net"], "acm-dns", 47, "", "main"),
    _c("sso.example.com", ["sso.example.com"], "acm-dns", 180, "Load balancer", "prod"),
]


def covers(san: str, host: str) -> bool:
    """RFC 6125: a wildcard stands for exactly one left-most label."""
    san, host = san.lower().strip(), host.lower().strip()
    if san.startswith("*."):
        head, _, rest = host.partition(".")
        return bool(head) and rest == san[2:]
    return san == host


def findings(c: Cert, window: int) -> list[dict]:
    out = []

    def add(level, code, text):
        out.append({"level": level, "code": code, "text": text})

    live = c.days_left if c.served_days_left is None else c.served_days_left
    if live < 0:
        add("high", "expired", f"Expired {-live} days ago")
    elif live <= window:
        add("high", "expiring", f"Endpoint certificate expires in {live} days")
    if not any(covers(s, c.host) for s in c.sans):
        add("high", "mismatch", f"Name mismatch: {', '.join(c.sans)} does not cover {c.host}")
    if c.served_days_left is not None and c.served_days_left != c.days_left:
        add("high", "stale", f"Renewed in ACM ({c.days_left} days) but the endpoint still serves the old one")
    if c.source == "server":
        add("medium", "manual", "Renewed by hand on the server")
    elif c.source == "imported":
        add("medium", "manual", "ACM does not renew imported certificates")
    elif c.source == "acm-email":
        add("medium", "manual", "Email validation: someone has to click to renew")
    elif not c.attached:
        add("medium", "unused", "Not attached to a service, so ACM will not renew it")
    return out


def review(certs: list[Cert], window: int, today: date) -> dict:
    rows = []
    for c in certs:
        live = c.days_left if c.served_days_left is None else c.served_days_left
        rows.append({
            **c.model_dump(),
            "source_label": SOURCES[c.source],
            "expires": (today + timedelta(days=live)).isoformat(),
            "live_days": live,
            "findings": findings(c, window),
        })
    rows.sort(key=lambda r: (not any(f["level"] == "high" for f in r["findings"]), r["live_days"]))
    codes = [f["code"] for r in rows for f in r["findings"]]
    return {
        "rows": rows,
        "summary": {
            "certificates": len(rows),
            "expired or expiring": codes.count("expired") + codes.count("expiring"),
            "name mismatch": codes.count("mismatch"),
            "old certificate served": codes.count("stale"),
            "will not auto-renew": codes.count("manual") + codes.count("unused"),
        },
    }


def _res(host: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in host.lower())


def terraform(c: Cert, window: int) -> str:
    n = _res(c.host)
    return f'''variable "zone_id" {{
  type = string
}}

variable "alert_topic_arn" {{
  type = string
}}

resource "aws_acm_certificate" "{n}" {{
  domain_name       = "{c.host.lower()}"
  validation_method = "DNS"

  lifecycle {{
    create_before_destroy = true
  }}
}}

resource "aws_route53_record" "{n}_validation" {{
  for_each = {{
    for o in aws_acm_certificate.{n}.domain_validation_options : o.domain_name => o
  }}

  zone_id = var.zone_id
  name    = each.value.resource_record_name
  type    = each.value.resource_record_type
  records = [each.value.resource_record_value]
  ttl     = 300
}}

resource "aws_acm_certificate_validation" "{n}" {{
  certificate_arn         = aws_acm_certificate.{n}.arn
  validation_record_fqdns = [for r in aws_route53_record.{n}_validation : r.fqdn]
}}

resource "aws_cloudwatch_metric_alarm" "{n}_expiry" {{
  alarm_name          = "cert-expiry-{c.host.lower()}"
  namespace           = "AWS/CertificateManager"
  metric_name         = "DaysToExpiry"
  dimensions          = {{ CertificateArn = aws_acm_certificate.{n}.arn }}
  statistic           = "Minimum"
  period              = 86400
  evaluation_periods  = 1
  comparison_operator = "LessThanOrEqualToThreshold"
  threshold           = {window}
  alarm_actions       = [var.alert_topic_arn]
}}
'''


def attach_terraform(c: Cert) -> str:
    n = _res(c.host)
    return f'''variable "listener_arn" {{
  type = string
}}

data "aws_acm_certificate" "{n}" {{
  domain      = "{c.host.lower()}"
  statuses    = ["ISSUED"]
  most_recent = true
}}

resource "aws_lb_listener_certificate" "{n}" {{
  listener_arn    = var.listener_arn
  certificate_arn = data.aws_acm_certificate.{n}.arn
}}
'''


def attach_fix(c: Cert) -> dict:
    """The certificate in ACM is good; it is only not on a listener."""
    notice = change_notice(
        f"Put the current ACM certificate for {c.host} on its listener",
        [f"{c.host} in the {c.account} account ({c.attached or 'no service yet'})",
         "No new certificate is requested"],
        ["No planned outage. New connections get the new certificate."],
        ["Point the listener back at the previous certificate ARN."],
        [f"openssl s_client -connect {c.host}:443 -servername {c.host} shows the new expiry date"],
    )
    steps = ["ACM already holds a good certificate. Attach it; if it is the listener default, change the default too."]
    return {"terraform": attach_terraform(c), "notice": notice, "steps": steps}


def fix(c: Cert, window: int) -> dict:
    codes = {f["code"] for f in findings(c, window)}
    if c.source == "acm-dns" and c.days_left > window and codes & {"stale", "unused"} and "mismatch" not in codes:
        return attach_fix(c)
    where = c.attached or "no service yet"
    steps = []
    if c.source == "server":
        steps.append("A free ACM certificate cannot be installed on a server. "
                     "Put a TLS listener on a load balancer in front of it first.")
    scope = [f"{c.host} in the {c.account} account ({where})",
             "Request an ACM certificate with DNS validation and add an expiry alarm"]
    notice = change_notice(
        f"Replace the TLS certificate on {c.host}",
        scope,
        ["No planned outage. The listener keeps the old certificate until the new one is issued.",
         "Clients that pin the old certificate will fail and need notice."],
        ["Point the listener back at the previous certificate ARN. Keep it for 14 days."],
        [f"openssl s_client -connect {c.host}:443 -servername {c.host} shows the new expiry date",
         f"Alarm cert-expiry-{c.host} is in state OK"],
    )
    return {"terraform": terraform(c, window), "notice": notice, "steps": steps}
