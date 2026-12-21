import re
from dataclasses import asdict, dataclass

from .hcl import Block, parse

TAGGABLE_PREFIX = ("aws_", "azurerm_")
UNTAGGABLE = {"aws_iam_role_policy", "aws_iam_role_policy_attachment", "aws_route", "aws_route_table_association", "azurerm_role_assignment",
              "azurerm_subnet", "azurerm_subnet_network_security_group_association", "azurerm_virtual_network_peering"}
SECRET_ATTR = re.compile(r"(password|secret|token|access_key|private_key)", re.I)
AWS_KEY = re.compile(r"AKIA[0-9A-Z]{16}")
SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")

RULES = {
    "IAC001": ("error", "Every variable has a type and a description"),
    "IAC002": ("warning", "Every output has a description"),
    "IAC003": ("error", "terraform block pins required_version and every provider version"),
    "IAC004": ("error", "Root modules use a remote backend (state is not local)"),
    "IAC005": ("error", "Taggable resources carry tags that merge var.tags"),
    "IAC006": ("error", "No secret or access key literal in code"),
    "IAC007": ("error", "Module sources are pinned to a version or ref"),
    "IAC008": ("warning", "Names are snake_case"),
    "IAC009": ("warning", "Security group and firewall rules do not open 0.0.0.0/0 to the world"),
}


@dataclass
class Finding:
    rule: str
    severity: str
    line: int
    message: str
    fix: str


def _add(out: list[Finding], rule: str, line: int, message: str, fix: str) -> None:
    out.append(Finding(rule, RULES[rule][0], line, message, fix))


def lint(source: str, root: bool = False) -> list[Finding]:
    blocks = parse(source)
    out: list[Finding] = []
    has_terraform = any(b.kind == "terraform" for b in blocks)
    for b in blocks:
        if b.kind == "variable":
            missing = [a for a in ("type", "description") if a not in b.attrs]
            if missing:
                _add(out, "IAC001", b.line, f'variable "{b.name}" has no {" or ".join(missing)}', f'add {missing[0]} = ... inside variable "{b.name}"')
        elif b.kind == "output" and "description" not in b.attrs:
            _add(out, "IAC002", b.line, f'output "{b.name}" has no description', f'add description = "..." inside output "{b.name}"')
        elif b.kind == "terraform":
            _terraform(b, out, root)
        elif b.kind == "resource":
            _resource(b, out)
        elif b.kind == "module":
            src = b.attrs.get("source", "").strip('"')
            local = src.startswith(("./", "../"))
            if not local and "version" not in b.attrs and "ref=" not in src:
                _add(out, "IAC007", b.line, f'module "{b.name}" source {src} is not pinned', 'append ?ref=vX.Y.Z to the source or set version = "~> X.Y"')
        if b.kind in {"variable", "output", "resource", "module", "data"} and not SNAKE.match(b.name):
            _add(out, "IAC008", b.line, f'{b.kind} name "{b.name}" is not snake_case', "rename it to lower snake_case")
    if (root or has_terraform) and not has_terraform:
        _add(out, "IAC003", 1, "no terraform block", "add terraform { required_version = ... required_providers { ... } }")
    for n, line in enumerate(source.splitlines(), 1):
        if AWS_KEY.search(line):
            _add(out, "IAC006", n, "an AWS access key id is in the source", "remove it, rotate it, and use an IAM role or OIDC federation")
    return sorted(out, key=lambda f: (f.line, f.rule))


def _terraform(b: Block, out: list[Finding], root: bool) -> None:
    if "required_version" not in b.attrs:
        _add(out, "IAC003", b.line, "terraform block has no required_version", 'add required_version = ">= 1.6, < 2.0"')
    rp = next((c for c in b.children if c.kind == "required_providers"), None)
    if rp is None:
        _add(out, "IAC003", b.line, "terraform block has no required_providers", "declare each provider with source and version")
    else:
        for name, val in rp.attrs.items():
            if "version" not in val:
                _add(out, "IAC003", rp.line, f"provider {name} has no version constraint", f'add version = "~> X.Y" to {name}')
    backend = next((c for c in b.children if c.kind == "backend"), None)
    cloud = next((c for c in b.children if c.kind == "cloud"), None)
    if root and backend is None and cloud is None:
        _add(out, "IAC004", b.line, "no remote backend: state would be a local file", 'add backend "s3" { ... use_lockfile = true } or backend "azurerm" { ... }')


def _resource(b: Block, out: list[Finding]) -> None:
    rtype = b.labels[0] if b.labels else ""
    if rtype.startswith(TAGGABLE_PREFIX) and rtype not in UNTAGGABLE and not rtype.endswith(("_policy", "_attachment", "_association")):
        tags = b.attrs.get("tags", "")
        if "var.tags" not in tags and "local.tags" not in tags:
            _add(out, "IAC005", b.line, f"{rtype}.{b.name} does not merge var.tags", "set tags = merge(var.tags, { Name = ... })" if rtype.startswith("aws_") else "set tags = merge(var.tags, { ... })")
    for attr, val in b.attrs.items():
        if SECRET_ATTR.search(attr) and re.match(r'^"[^"$]{4,}"$', val) and not val.startswith('"var.'):
            _add(out, "IAC006", b.line, f'{rtype}.{b.name} sets {attr} to a literal', "read it from a secrets manager or a sensitive variable")
    if _world_inbound(b, rtype):
        _add(out, "IAC009", b.line, f"{rtype}.{b.name} opens 0.0.0.0/0 inbound", "restrict to the load balancer or a known CIDR")


def _world_inbound(b: Block, rtype: str) -> bool:
    if any(c.kind == "ingress" and "0.0.0.0/0" in c.body for c in b.children):
        return True
    if rtype == "aws_security_group_rule":
        return b.attrs.get("type", "") == '"ingress"' and "0.0.0.0/0" in b.body
    if rtype == "azurerm_network_security_rule":
        return '"Inbound"' in b.attrs.get("direction", "") and ('"*"' in b.attrs.get("source_address_prefix", "") or "0.0.0.0/0" in b.body)
    return False


def report(source: str, root: bool = False) -> dict:
    findings = lint(source, root)
    errors = sum(f.severity == "error" for f in findings)
    warnings = len(findings) - errors
    return {
        "findings": [asdict(f) for f in findings],
        "errors": errors,
        "warnings": warnings,
        "gate": "pass" if errors == 0 else "block",
        "score": max(0, 100 - 20 * errors - 5 * warnings),
        "rules": {k: {"severity": v[0], "title": v[1]} for k, v in RULES.items()},
    }
