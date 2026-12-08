"""What each class of finding means: CVSS vector, why it matters, the fix. Severity comes from the vector."""
from __future__ import annotations

from gateway_appsec.cvss import base_score, severity

P = "CVSS:3.1/"
KB: dict[str, dict] = {
    "bola": {
        "cls": "tenant-isolation", "title": "Cross-tenant read of spend logs (BOLA)", "owasp": "API1 Broken Object Level Authorization",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N",
        "why": "The team_id query parameter is trusted, so any key can read another team's spend and prompt notes.",
        "fix": "Ignore team_id for non-admin keys; always filter by the team on the authenticated identity.",
        "patch": "-    team = query.get(\"team_id\") or ident[\"team\"]\n+    team = ident[\"team\"] if ident[\"role\"] != \"admin\" else query.get(\"team_id\", ident[\"team\"])"},
    "authz-keygen": {
        "cls": "authz", "title": "Any key can mint admin keys (missing function-level authorization)", "owasp": "API5 Broken Function Level Authorization",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H",
        "why": "POST /key/generate is not marked admin-only, so a team key can create a key with role admin.",
        "fix": "Mark the route admin-only and reject role escalation above the caller's own role.",
        "patch": "-@route(\"POST\", \"/key/generate\")\n+@route(\"POST\", \"/key/generate\", admin=True)"},
    "sqli": {
        "cls": "injection", "title": "SQL injection in model lookup", "owasp": "API8 Security Misconfiguration / CWE-89",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N",
        "why": "The model name is formatted into the SQL string, so a UNION query reads the keys table.",
        "fix": "Bind the value as a parameter.",
        "patch": "-    query = \"SELECT ... WHERE name = '%s'\" % model\n-    return self.db.execute(query).fetchall()\n+    return self.db.execute(\"SELECT ... WHERE name = ?\", (model,)).fetchall()"},
    "ssrf": {
        "cls": "ssrf", "title": "SSRF through image_url fetch", "owasp": "API7 Server Side Request Forgery",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:C/C:H/I:N/A:N",
        "why": "image_url is fetched with no host check, so the gateway returns cloud metadata credentials and internal banners.",
        "fix": "Resolve the host, reject loopback, link-local and private ranges, allow only https, and do not echo bodies.",
        "patch": "+    if ipaddress.ip_address(resolve(host)).is_private: raise ValueError(\"blocked address\")"},
    "default-key": {
        "cls": "secrets", "title": "Default master key compiled into the proxy", "owasp": "A07 Identification and Authentication Failures / CWE-798",
        "vector": P + "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "why": "When PROXY_MASTER_KEY is unset the gateway accepts sk-1234 as admin, and the default is public in the source.",
        "fix": "Refuse to start without a master key; generate one at install time.",
        "patch": "-MASTER_KEY = os.environ.get(\"PROXY_MASTER_KEY\", \"sk-1234\")\n+MASTER_KEY = os.environ[\"PROXY_MASTER_KEY\"]"},
    "jwt-none": {
        "cls": "authn", "title": "JWT with alg none is accepted", "owasp": "API2 Broken Authentication / CWE-347",
        "vector": P + "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "why": "decode_jwt returns the claims of an unsigned token, so anyone can claim any team and role.",
        "fix": "Pin the accepted algorithm list to HS256 and never branch on the token's own alg.",
        "patch": "-    if alg.lower() == \"none\":\n-        return claims"},
    "pickle": {
        "cls": "deserialization", "title": "Unsafe deserialization of imported cache", "owasp": "CWE-502",
        "vector": P + "AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H",
        "why": "pickle.loads on a request field runs attacker-chosen code; admin-only today, one auth bug away from open.",
        "fix": "Use JSON for the cache format; never unpickle data that crossed a trust boundary.",
        "patch": "-    return pickle.loads(base64.b64decode(blob))\n+    return json.loads(base64.b64decode(blob))"},
    "log-secret": {
        "cls": "data-exposure", "title": "Bearer tokens written to logs and served to any key", "owasp": "API3 Excessive Data Exposure / CWE-532",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N",
        "why": "The full Authorization header is logged and /debug/logs returns it, so one team can replay another team's key.",
        "fix": "Log a key fingerprint, not the header; restrict the log route to admin.",
        "patch": "-    LOG.append(f\"{method} {path} authorization={headers.get('authorization')}\")\n+    LOG.append(f\"{method} {path} key={fingerprint(headers)}\")"},
    "tool-abuse": {
        "cls": "llm-tool-abuse", "title": "Prompt injection reaches a secret-reading tool", "owasp": "LLM06 Excessive Agency / LLM01 Prompt Injection",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:C/C:H/I:N/A:N",
        "why": "A tool call found in untrusted text is executed with no per-key allowlist, and read_secret is registered.",
        "fix": "Allowlist tools per key, drop read_secret from the model-callable registry, require confirmation for sensitive tools.",
        "patch": "-    \"read_secret\": lambda args: SECRETS.get(args.get(\"name\", \"\"), \"\"),"},
    "ci-pwn": {
        "cls": "cicd", "title": "Release workflow runs untrusted PR code with secrets", "owasp": "CICD-SEC-4 Poisoned Pipeline Execution",
        "vector": P + "AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:N",
        "why": "pull_request_target with a checkout of the PR head, write-all permissions and the PR title expanded into a shell step.",
        "fix": "Use pull_request for untrusted code, pass event fields through env, set least-privilege permissions, pin actions by SHA.",
        "patch": "-on:\n-  pull_request_target:\n+on:\n+  pull_request:\n-permissions: write-all\n+permissions: {contents: read}"},
    "docker-root": {
        "cls": "container", "title": "Image runs as root and pipes a remote script into a shell", "owasp": "CIS Docker 4.1 / CWE-494",
        "vector": P + "AV:L/AC:H/PR:L/UI:N/S:U/C:H/I:H/A:N",
        "why": "No USER instruction, a floating base tag and curl | sh at build time.",
        "fix": "Pin the base image by digest, verify downloads by checksum, add a non-root USER.",
        "patch": "-RUN curl -sSL https://get.example.invalid/install.sh | sh\n+RUN useradd -u 1001 app\n+USER app"},
    "dep-confusion": {
        "cls": "supply-chain", "title": "Dependency confusion exposure in requirements", "owasp": "CICD-SEC-3 Dependency Chain Abuse",
        "vector": P + "AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "why": "An internal package name is resolved through --extra-index-url without a pin or hash, so a higher version on the public index wins.",
        "fix": "Use --index-url for the private index only, pin with hashes, claim the internal names on the public index.",
        "patch": "-acme-gw-core>=1.0\n+acme-gw-core==1.4.2 --hash=sha256:<digest>"},
    "authz-gap": {
        "cls": "authz", "title": "Route allows an identity the policy denies", "owasp": "API5",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:L/A:N",
        "why": "The generated authorization matrix found a status code the owner's policy does not allow.",
        "fix": "Enforce the route's role requirement in the dispatcher.", "patch": ""},
    "cmd-inj": {
        "cls": "command-injection", "title": "subprocess call", "owasp": "CWE-78",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H", "why": "", "fix": "", "patch": ""},
    "sql-dyn": {
        "cls": "injection", "title": "Dynamic SQL string", "owasp": "CWE-89",
        "vector": P + "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N", "why": "", "fix": "", "patch": ""},
    "anon-route": {
        "cls": "missing-auth", "title": "Route reachable without a key", "owasp": "API2",
        "vector": P + "AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N", "why": "", "fix": "", "patch": ""},
}
for _k in KB.values():
    _k["cvss"] = base_score(_k["vector"])
    _k["severity"] = severity(_k["cvss"])

SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "none": 4}
