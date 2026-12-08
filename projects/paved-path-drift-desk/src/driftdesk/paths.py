"""The paved paths, and the built-in edits used when no model answer passes the gate."""
import re

# effort_weeks are planning assumptions, shown as such on the page.
PATHS = {
    "workload-identity": {"title": "Keyless workload identity for CI and services", "effort_weeks": 4, "rule_hint": {
        "static-key": "replace the static key with a role or workload identity",
        "oidc-no-subject": "add a condition on the token's sub claim naming one repository and branch"}},
    "least-privilege": {"title": "Role module that only grants named actions", "effort_weeks": 6, "rule_hint": {
        "iam-wildcard": "list the specific actions and specific resource ARNs; no * actions or resources",
        "iam-primitive-role": "use a narrow predefined role instead of roles/owner or roles/editor",
        "iam-public": "name the specific principal instead of everyone",
        "cluster-admin": "bind a namespaced, narrow role instead of cluster-admin"}},
    "secret-store": {"title": "Secrets come from a secret manager at run time", "effort_weeks": 3, "rule_hint": {
        "secret-literal": "replace the literal value with a reference to a secret manager entry"}},
    "private-ingress": {"title": "Private by default, access through the identity-aware proxy", "effort_weeks": 3, "rule_hint": {
        "open-admin-port": "allow only the private range 10.0.0.0/8",
        "public-bucket": "make the bucket private",
        "edge-open": "require the company email domain, or strict TLS"}},
    "hardened-service": {"title": "Service template: non-root, digest-pinned, minimal image", "effort_weeks": 4, "rule_hint": {
        "privileged-pod": "set securityContext runAsNonRoot: true and privileged: false",
        "mutable-image": "pin the image by @sha256 digest"}},
    "pinned-pipeline": {"title": "Shared pipeline with pinned steps and a read-only token", "effort_weeks": 2, "rule_hint": {
        "unpinned-action": "pin each uses: to a 40 character commit sha",
        "ci-write-all": "set permissions to contents: read",
        "ci-untrusted-code": "use the pull_request trigger instead of pull_request_target"}},
}


def _sub(pattern, repl):
    return lambda block: re.sub(pattern, repl, block)


TEMPLATES = {
    "open-admin-port": _sub(r'"0\.0\.0\.0/0"', '"10.0.0.0/8"'),
    "public-bucket": _sub(r'(acl\s*=\s*)"public[a-z-]*"', r'\1"private"'),
    "iam-primitive-role": _sub(r'"roles/(owner|editor)"', '"roles/viewer"'),
    "ci-write-all": _sub(r"permissions:[ \t]*write-all", "permissions:\n  contents: read"),
    "ci-untrusted-code": _sub(r"\bpull_request_target\b", "pull_request"),
    "secret-literal": _sub(r'(?m)^(\s*)([A-Za-z0-9_]*(?i:password|secret|token|api_?key)[A-Za-z0-9_]*)(\s*=\s*)"[^"\n]+"',
                           r"\1\2\3data.aws_secretsmanager_secret_version.\2.secret_string"),
}
