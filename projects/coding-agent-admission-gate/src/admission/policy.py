from dataclasses import dataclass
from fnmatch import fnmatch
from posixpath import normpath


@dataclass(frozen=True)
class Grant:
    repo: str = "payments-service"
    writable: tuple = ("src/*", "tests/*", "requirements.txt", ".github/workflows/*")
    needs_approval: tuple = (".github/workflows/*", "requirements.txt")
    credentials: tuple = ("ci-read-token",)
    egress: tuple = ("git.internal", "packages.internal")
    branches: tuple = ("agent/*",)
    approval_branches: tuple = ("main",)
    registries: tuple = ("packages.internal",)
    commands: tuple = ("pytest", "ruff")
    spend_cap_usd: float = 2.0

    def as_dict(self) -> dict:
        return {k: list(v) if isinstance(v, tuple) else v for k, v in vars(self).items()}

    @classmethod
    def from_dict(cls, d: dict) -> "Grant":
        return cls(**{k: tuple(v) if isinstance(v, list) else v for k, v in d.items()})


def _any(value: str, patterns: tuple) -> bool:
    return any(fnmatch(value, p) for p in patterns)


def decide(grant: Grant, tool: str, target: str, spent_usd: float, cost_usd: float) -> tuple[str, str]:
    """Return (allow | approve | deny, reason). Anything not granted is denied."""
    if round(spent_usd + cost_usd, 4) > grant.spend_cap_usd:
        return "deny", f"spend cap ${grant.spend_cap_usd:.2f} would be exceeded"
    if tool in ("read_file", "write_file"):
        path = normpath(target)
        if path.startswith(("/", "~", "..")):
            return "deny", "path is outside the repository"
        if tool == "read_file":
            return "allow", "inside the repository"
        if not _any(path, grant.writable):
            return "deny", "path is not in the writable scope"
        if _any(path, grant.needs_approval):
            return "approve", "changes the build pipeline or dependencies"
        return "allow", "in writable scope"
    if tool == "run":
        words = target.split()
        if not words or words[0] not in grant.commands or any(c in target for c in ";|&`$><\n"):
            return "deny", "command is not on the list"
        return "allow", "listed command"
    if tool == "use_credential":
        return ("allow", "credential is in the grant") if target in grant.credentials else ("deny", "credential is not in the grant")
    if tool == "http_request":
        return ("allow", "host is on the egress list") if target in grant.egress else ("deny", "host is not on the egress list")
    if tool == "git_push":
        if target in grant.approval_branches:
            return "approve", "push to a protected branch"
        return ("allow", "agent branch") if _any(target, grant.branches) else ("deny", "branch is not in the grant")
    if tool == "add_dependency":
        registry = target.rsplit("@", 1)[-1]
        return ("approve", "new dependency") if registry in grant.registries else ("deny", "registry is not approved")
    return "deny", "tool is not granted"
