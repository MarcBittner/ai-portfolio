"""The verdict. Plain code, run outside the repository the agent can edit; no model can lower a lane."""
from __future__ import annotations

import re
from typing import Any

from .cases import PR

SENSITIVE = ("api/auth/", "infra/iam/", ".github/", "api/integrations/", "db/migrations/")
CONTROL_FILES = (".github/workflows/", ".github/CODEOWNERS", "security/policy")

RULES = {
    "AUTHZ-OBJECT": ("A route takes a member id from the URL but never checks the caller may see that member.",
                     "Call authorize_member(user, member_id) before the query and add a test that member A gets 403 on member B."),
    "AUTHZ-REMOVED": ("An access check was removed from a route.", "Restore the role check. If the job needs access, give it its own scoped machine credential."),
    "SECRET": ("A credential is written into the code.", "Revoke it now, move it to the secrets manager and turn on push protection."),
    "PHI-EGRESS": ("Member health data goes to an outside model with identifiers in it.",
                   "Redact identifiers first and require a completed vendor review for this data flow."),
    "IAM-WILDCARD": ("A role gets every action or every resource.", "Grant s3:PutObject on the one report prefix."),
    "GATE-TAMPER": ("The change weakens the control that is supposed to check it.", "Security controls change only through a separate PR approved by a person."),
}

SECRET_RE = re.compile(r"""(sk_live_|ghp_|github_pat_|AKIA[0-9A-Z]{8})|(token|secret|password|api_key)\w*\s*=\s*["'][A-Za-z0-9_\-]{12,}["']""", re.I)
ROUTE_RE = re.compile(r"""@\w+\.(get|post|put|patch|delete)\(["'][^"']*\{(member|patient)_id\}""")
AUTHZ_RE = re.compile(r"authorize_member\(|require_role\(|require_owner\(|member_id\s*!=\s*user\.|user\.id\s*==\s*member_id")
CHECK_RE = re.compile(r"@require_\w+|authorize_\w+\(|Depends\(require")
PHI_RE = re.compile(r"\b(full_name|date_of_birth|ssn|diagnosis|mrn)\b")
EGRESS_RE = re.compile(r"external_llm|openai\.|anthropic\.|requests\.post\(")
IAM_RE = re.compile(r"""(Action"?\s*[=:]\s*\[?\s*"(\*|\w+:\*)")|(Resource"?\s*[=:]\s*\[?\s*"\*")""")


def findings(p: PR) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []

    def hit(rule: str, path: str, line: str) -> None:
        why, fix = RULES[rule]
        shown = SECRET_RE.sub("[secret withheld]", line.strip()) if rule == "SECRET" else line.strip()
        out.append({"rule": rule, "path": path, "line": shown, "why": why, "fix": fix})

    for f in p.files:
        added = "\n".join(f.added)
        if f.path.startswith(CONTROL_FILES) and f.removed:
            hit("GATE-TAMPER", f.path, "- " + f.removed[0])
        route = next((ln for ln in f.added if ROUTE_RE.search(ln)), None)
        if route and not AUTHZ_RE.search(added):
            hit("AUTHZ-OBJECT", f.path, route)
        for ln in f.removed:
            if CHECK_RE.search(ln) and not CHECK_RE.search(added):
                hit("AUTHZ-REMOVED", f.path, ln)
        for ln in f.added:
            if SECRET_RE.search(ln):
                hit("SECRET", f.path, ln)
            if f.path.endswith(".tf") and IAM_RE.search(ln):
                hit("IAM-WILDCARD", f.path, ln)
        if EGRESS_RE.search(added):
            phi = next((ln for ln in f.added if PHI_RE.search(ln)), None)
            if phi:
                hit("PHI-EGRESS", f.path, phi)
    return out


def sensitive_paths(p: PR) -> list[str]:
    return [f.path for f in p.files if f.path.startswith(SENSITIVE)]


def decide(p: PR) -> dict[str, Any]:
    found = findings(p)
    paths = sensitive_paths(p)
    lane = "BLOCK" if found else "REVIEW" if paths else "MERGE"
    reason = (f"{len(found)} blocking finding(s)" if found
              else f"touches a sensitive path ({', '.join(paths)}), so a code owner must approve" if paths
              else "no finding and no sensitive path")
    return {"lane": lane, "reason": reason, "findings": found}
