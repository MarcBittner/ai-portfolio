"""First-match zone firewall: audit a rule base against what the business requires."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Rule:
    name: str
    src: str
    dst: str
    port: str
    action: str
    log: bool = False


ZONES = {
    "guest": "Guest Wi-Fi",
    "corp": "Office laptops",
    "pos": "Card terminals",
    "carddata": "Card data servers",
    "warehouse": "Warehouse scanners",
    "vendor": "Vendor VPN",
    "mgmt": "Network management",
    "internet": "Internet",
}
PORTS = {"443": "HTTPS", "80": "HTTP", "22": "SSH", "23": "Telnet", "3389": "Remote desktop", "5060": "SIP"}

RULES = [
    Rule("guest-web", "guest", "internet", "443", "allow"),
    Rule("pos-to-processor", "pos", "internet", "443", "allow", True),
    Rule("pos-to-carddata", "pos", "carddata", "443", "allow"),
    Rule("temp-printer-fix", "guest", "any", "any", "allow"),
    Rule("block-guest-cde", "guest", "carddata", "any", "deny", True),
    Rule("vendor-support", "vendor", "any", "3389", "allow"),
    Rule("mgmt-telnet", "mgmt", "any", "23", "allow"),
    Rule("mgmt-ssh", "mgmt", "any", "22", "allow", True),
    Rule("corp-out", "corp", "internet", "any", "allow"),
    Rule("warehouse-wms", "warehouse", "internet", "443", "allow"),
    Rule("default-deny", "any", "any", "any", "deny", True),
]

# (what the business requires, source, destination, port, expected action)
REQUIRED = [
    ("Guests cannot reach card data", "guest", "carddata", "443", "deny"),
    ("Guests cannot reach office laptops", "guest", "corp", "3389", "deny"),
    ("Vendors cannot reach card data", "vendor", "carddata", "3389", "deny"),
    ("No Telnet to card data", "mgmt", "carddata", "23", "deny"),
    ("Card terminals reach the processor", "pos", "internet", "443", "allow"),
    ("Card terminals reach card data", "pos", "carddata", "443", "allow"),
    ("Admins can SSH to card data", "mgmt", "carddata", "22", "allow"),
    ("Scanners reach the warehouse system", "warehouse", "internet", "443", "allow"),
]


def _covers(a: str, b: str) -> bool:
    return a == "any" or a == b


def decide(rules: list[Rule], src: str, dst: str, port: str) -> Rule | None:
    for r in rules:
        if _covers(r.src, src) and _covers(r.dst, dst) and _covers(r.port, port):
            return r
    return None


def shadowed(rules: list[Rule]) -> list[tuple[Rule, Rule]]:
    out = []
    for i, r in enumerate(rules):
        for earlier in rules[:i]:
            if _covers(earlier.src, r.src) and _covers(earlier.dst, r.dst) and _covers(earlier.port, r.port):
                out.append((r, earlier))
                break
    return out


def findings(rules: list[Rule]) -> list[dict]:
    out = []
    for text, src, dst, port, want in REQUIRED:
        hit = decide(rules, src, dst, port)
        got = hit.action if hit else "deny"
        if got != want:
            rule = hit.name if hit else "no rule"
            out.append({"severity": "high", "rule": rule, "text": f"Broken requirement: {text} ({rule} {got}s it)."})
    for r, earlier in shadowed(rules):
        out.append(
            {"severity": "high" if r.action == "deny" else "low", "rule": r.name,
             "text": f"{r.name} can never match: {earlier.name} above it catches the same traffic."}
        )
    for r in rules:
        if r.action != "allow":
            continue
        if r.port == "23":
            out.append({"severity": "high", "rule": r.name, "text": f"{r.name} allows Telnet, which sends passwords in clear text."})
        if "carddata" in (r.src, r.dst) and not r.log:
            out.append({"severity": "medium", "rule": r.name, "text": f"{r.name} touches card data and is not logged."})
        if r.src == "vendor" and r.dst == "any":
            out.append({"severity": "medium", "rule": r.name, "text": f"{r.name} gives vendors every zone; name the one they support."})
    return out


def proposed(rules: list[Rule]) -> list[Rule]:
    out = []
    for r in rules:
        if r.name in ("temp-printer-fix", "mgmt-telnet"):
            continue
        if r.name == "vendor-support":
            r = Rule(r.name, "vendor", "warehouse", "3389", "allow", True)
        if r.name == "pos-to-carddata":
            r = Rule(r.name, r.src, r.dst, r.port, r.action, True)
        out.append(r)
    return out


def _line(r: Rule) -> str:
    log = " log" if r.log else ""
    return f"{r.name}: {r.action} {r.src} -> {r.dst} port {r.port}{log}"


def change_set(before: list[Rule], after: list[Rule]) -> dict:
    old = {r.name: r for r in before}
    new = {r.name: r for r in after}
    apply, rollback = [], []
    for name, r in old.items():
        if name not in new:
            apply.append(f"remove  {_line(r)}")
            rollback.append(f"restore {_line(r)}  (position {before.index(r) + 1})")
        elif new[name] != r:
            apply.append(f"replace {_line(new[name])}")
            rollback.append(f"replace {_line(r)}")
    return {"apply": apply, "rollback": rollback}


def audit(fixed: bool) -> dict:
    rules = proposed(RULES) if fixed else RULES
    checks = []
    for text, src, dst, port, want in REQUIRED:
        hit = decide(rules, src, dst, port)
        checks.append({"text": text, "rule": hit.name if hit else None, "passes": (hit.action if hit else "deny") == want})
    return {
        "rules": [asdict(r) for r in rules],
        "findings": findings(rules),
        "checks": checks,
        "change": change_set(RULES, proposed(RULES)),
    }
