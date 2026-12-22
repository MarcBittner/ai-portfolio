import ipaddress
import random
from bisect import bisect_left
from collections import Counter, defaultdict

from pydantic import BaseModel, Field, field_validator

from .notice import change_notice

WINDOW = 300
BROWSER = "Mozilla/5.0"
CLASSES = {
    "customer": ("Customers", False),
    "batch": ("Client batch download", False),
    "stuffing": ("Password stuffing, few addresses", True),
    "slow": ("Password stuffing, spread thin", True),
    "scraper": ("Scraper bot", True),
    "injection": ("SQL injection probes", True),
}


class Rules(BaseModel):
    login_limit: int = Field(default=1000, ge=10, le=100000)
    api_limit: int = Field(default=2000, ge=10, le=100000)
    block_scripts: bool = False
    block_sqli: bool = False
    allow: list[str] = Field(default_factory=list, max_length=20)
    mode: str = Field(default="count", pattern="^(count|block)$")

    @field_validator("allow")
    @classmethod
    def cidrs(cls, v):
        out = []
        for item in v:
            try:
                out.append(str(ipaddress.IPv4Network(item.strip(), strict=False)))
            except ValueError as e:
                raise ValueError(f"{item} is not an IPv4 address or range") from e
        return out


def sample() -> list[dict]:
    rnd = random.Random(7)
    reqs: list[dict] = []

    def add(kind, ip, path, n, ua=BROWSER, query=""):
        for _ in range(n):
            reqs.append({"t": rnd.randrange(600), "kind": kind, "ip": ip, "path": path, "ua": ua, "query": query})

    for i in range(1, 121):
        ip = f"198.51.100.{i}"
        add("customer", ip, "/login", rnd.randint(1, 3))
        add("customer", ip, "/api/quotes", rnd.randint(2, 14))
        add("customer", ip, "/products", rnd.randint(1, 4))
    add("batch", "203.0.113.40", "/api/files", 640, ua="python-requests/2.32")
    for i in (11, 12, 13):
        add("stuffing", f"192.0.2.{i}", "/login", 160, ua="python-requests/2.19")
    for i in range(100, 160):
        add("slow", f"192.0.2.{i}", "/login", 4)
    add("scraper", "192.0.2.77", "/products", 420, ua="Scrapy/2.11")
    for i in (201, 202):
        add("injection", f"192.0.2.{i}", "/api/quotes", 18, query="symbol=X' UNION SELECT password FROM users--")
    reqs.sort(key=lambda r: (r["t"], r["ip"], r["path"]))
    return reqs


SAMPLE = sample()


def replay(rules: Rules, reqs: list[dict] | None = None) -> dict:
    reqs = SAMPLE if reqs is None else reqs
    nets = [ipaddress.IPv4Network(a) for a in rules.allow]
    seen: dict[tuple, list[int]] = defaultdict(list)
    total, hit, by_rule, offenders = Counter(), Counter(), Counter(), Counter()
    for r in reqs:
        total[r["kind"]] += 1
        if any(ipaddress.IPv4Address(r["ip"]) in n for n in nets):
            continue
        rule = None
        if rules.block_sqli and "union select" in r["query"].lower():
            rule = "SQL injection match"
        elif rules.block_scripts and r["ua"].lower().startswith(("python-requests", "scrapy", "curl")):
            rule = "Scripted user agent"
        else:
            for prefix, limit, name in (("/login", rules.login_limit, "Login rate limit"),
                                        ("/api/", rules.api_limit, "API rate limit")):
                if r["path"].startswith(prefix):
                    times = seen[(prefix, r["ip"])]
                    times.append(r["t"])
                    if len(times) - bisect_left(times, r["t"] - WINDOW + 1) > limit:
                        rule = name
        if rule:
            hit[r["kind"]] += 1
            by_rule[rule] += 1
            offenders[(r["ip"], r["kind"])] += 1
    rows = [{"kind": k, "label": label, "attack": attack, "requests": total[k], "matched": hit[k]}
            for k, (label, attack) in CLASSES.items() if total[k]]
    return {
        "mode": rules.mode,
        "requests": len(reqs),
        "rows": rows,
        "attack_requests": sum(r["requests"] for r in rows if r["attack"]),
        "attack_matched": sum(r["matched"] for r in rows if r["attack"]),
        "good_requests": sum(r["requests"] for r in rows if not r["attack"]),
        "good_matched": sum(r["matched"] for r in rows if not r["attack"]),
        "by_rule": dict(by_rule),
        "top": [{"ip": ip, "label": CLASSES[k][0], "matched": n} for (ip, k), n in offenders.most_common(6)],
    }


def terraform(rules: Rules) -> str:
    action = "block {}" if rules.mode == "block" else "count {}"
    parts = []

    def visibility(name):
        return f'''    visibility_config {{
      cloudwatch_metrics_enabled = true
      metric_name                = "{name}"
      sampled_requests_enabled   = true
    }}'''

    def rule(name, priority, statement):
        parts.append(f'''  rule {{
    name     = "{name}"
    priority = {priority}

    action {{
      {action}
    }}

{statement}

{visibility(name)}
  }}
''')

    if rules.allow:
        parts.append(f'''  rule {{
    name     = "allow-known-clients"
    priority = 0

    action {{
      allow {{}}
    }}

    statement {{
      ip_set_reference_statement {{
        arn = aws_wafv2_ip_set.known_clients.arn
      }}
    }}

{visibility("allow-known-clients")}
  }}
''')

    def match(field, constraint, value, pad):
        return "\n".join(pad + line for line in (
            "byte_match_statement {",
            f'  positional_constraint = "{constraint}"',
            f'  search_string         = "{value}"',
            "  field_to_match {",
            *(f"    {line}" for line in field.split("\n")),
            "  }",
            "  text_transformation {",
            "    priority = 0",
            '    type     = "LOWERCASE"',
            "  }",
            "}",
        ))

    priority = 1
    if rules.block_sqli:
        parts.append(f'''  rule {{
    name     = "aws-sqli"
    priority = {priority}

    override_action {{
      {"none {}" if rules.mode == "block" else "count {}"}
    }}

    statement {{
      managed_rule_group_statement {{
        vendor_name = "AWS"
        name        = "AWSManagedRulesSQLiRuleSet"
      }}
    }}

{visibility("aws-sqli")}
  }}
''')
        priority += 1
    if rules.block_scripts:
        agents = "\n".join(
            "        statement {\n"
            + match('single_header {\n  name = "user-agent"\n}', "STARTS_WITH", ua, " " * 10)
            + "\n        }"
            for ua in ("python-requests", "scrapy", "curl")
        )
        rule("scripted-agents", priority,
             f"    statement {{\n      or_statement {{\n{agents}\n      }}\n    }}")
        priority += 1
    for name, path, limit in (("login-rate", "/login", rules.login_limit), ("api-rate", "/api/", rules.api_limit)):
        rule(name, priority, f'''    statement {{
      rate_based_statement {{
        limit                 = {limit}
        aggregate_key_type    = "IP"
        evaluation_window_sec = {WINDOW}

        scope_down_statement {{
{match("uri_path {}", "STARTS_WITH", path, " " * 10)}
        }}
      }}
    }}''')
        priority += 1
    ipset = ""
    if rules.allow:
        addresses = ", ".join(f'"{a}"' for a in rules.allow)
        ipset = f'''resource "aws_wafv2_ip_set" "known_clients" {{
  name               = "known-clients"
  scope              = "REGIONAL"
  ip_address_version = "IPV4"
  addresses          = [{addresses}]
}}

'''
    body = "\n".join(parts)
    return f'''{ipset}resource "aws_wafv2_web_acl" "customer_apps" {{
  name  = "customer-apps"
  scope = "REGIONAL"

  default_action {{
    allow {{}}
  }}

{body}
  visibility_config {{
    cloudwatch_metrics_enabled = true
    metric_name                = "customer-apps"
    sampled_requests_enabled   = true
  }}
}}
'''


def cloudflare(rules: Rules) -> str:
    action = "Block" if rules.mode == "block" else "Log"
    skip = f" and not ip.src in {{{' '.join(rules.allow)}}}" if rules.allow else ""
    out = []
    if rules.block_scripts:
        ua = " or ".join(f'starts_with(lower(http.user_agent), "{a}")' for a in ("python-requests", "scrapy", "curl"))
        out.append(f"Custom rule, action {action}:\n  ({ua}){skip}")
    if rules.block_sqli:
        out.append("Managed rules: turn on the SQL injection rules of the Cloudflare Managed Ruleset")
    for path, limit in (("/login", rules.login_limit), ("/api/", rules.api_limit)):
        out.append(f'Rate limiting rule, action {action}, {limit} requests per 5 minutes per IP:\n'
                   f'  starts_with(http.request.uri.path, "{path}"){skip}')
    return "\n\n".join(out) + "\n"


def plan(rules: Rules) -> dict:
    res = replay(rules)
    verb = "block" if rules.mode == "block" else "count only"
    notice = change_notice(
        f"WAF and rate limit rules on customer applications ({verb})",
        [f"Login: {rules.login_limit} requests per 5 minutes per IP. API: {rules.api_limit}.",
         f"Allowed without checks: {', '.join(rules.allow) or 'nobody'}"],
        [f"On the replayed sample: {res['attack_matched']} of {res['attack_requests']} attack requests matched",
         f"{res['good_matched']} of {res['good_requests']} legitimate requests matched"],
        ["Set every rule action back to count and apply. No resources are destroyed."],
        ["Compare the WAF sampled requests with this replay after 30 minutes",
         "Support confirms no client reports failed logins or downloads"],
    )
    return {**res, "terraform": terraform(rules), "cloudflare": cloudflare(rules), "notice": notice}
