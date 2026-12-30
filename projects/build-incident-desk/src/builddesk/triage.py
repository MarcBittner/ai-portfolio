"""Rules that read a failed Bazel client log: likely cause, whose side it is on, what to run next."""

import re

SERVICE, BUILD, ACCESS = "build service", "the customer's build", "network or credentials"

# Order is priority: a lost cache blob or an expired certificate often also prints a generic UNAVAILABLE.
RULES = [
    {"id": "lost-blob", "title": "A cached file is gone", "side": SERVICE,
     "find": r"CacheNotFoundException|Missing digest|lost inputs?\b|FAILED_PRECONDITION.*(blob|missing)|NOT_FOUND.*(blob|digest)",
     "means": "The cache said it had a file and could not hand it over, usually because it was evicted during the build.",
     "next": ["Rerun with --experimental_remote_cache_eviction_retries=5 so Bazel rebuilds the lost input",
              "Look up the digest in the cache's eviction log for the time of the build",
              "Compare the cache's oldest entry age with the length of this build"],
     "fix": "Keep every blob a running build refers to until that build ends."},
    {"id": "cert", "title": "Certificate rejected", "side": ACCESS,
     "find": r"CERTIFICATE_VERIFY_FAILED|certificate (has )?expired|SSLHandshakeException|PKIX path",
     "means": "The TLS handshake failed, so no request reached the cluster.",
     "next": ["Read the certificate's end date: openssl s_client -connect HOST:443 | openssl x509 -noout -dates",
              "Check the client certificate the credential helper hands out, not only the server's"],
     "fix": "Warn the account owner two weeks before a certificate ends."},
    {"id": "auth", "title": "Not allowed in", "side": ACCESS,
     "find": r"\bUNAUTHENTICATED\b|\bPERMISSION_DENIED\b",
     "means": "The cluster answered and refused the caller.",
     "next": ["Run the --credential_helper by hand and read the expiry of what it prints",
              "Check whether this CI identity may write to the cache or only read it"],
     "fix": "Name the missing permission and the identity in the error itself."},
    {"id": "oom", "title": "A worker ran out of memory", "side": BUILD,
     "find": r"exit (code )?137\b|\(Exit 137\)|OutOfMemoryError|oom-?kill",
     "means": "An action was killed for memory. It needs a larger worker or less memory.",
     "next": ["Run the action locally under /usr/bin/time -v and read the maximum resident set size",
              "Ask for a larger worker with exec_properties on that target"],
     "fix": "Report peak memory per action beside the failure."},
    {"id": "capacity", "title": "Cluster or quota is full", "side": SERVICE,
     "find": r"\bRESOURCE_EXHAUSTED\b",
     "means": "The service refused work: a quota, an executor queue or a message size limit.",
     "next": ["Read which limit the message names: quota, queue length or message size",
              "Plot queued actions and executor count for the ten minutes before the error"],
     "fix": "Say which limit was hit and what its value is."},
    {"id": "deadline", "title": "A call took too long", "side": SERVICE,
     "find": r"\bDEADLINE_EXCEEDED\b",
     "means": "A gRPC call did not finish inside --remote_timeout.",
     "next": ["Capture the calls with --remote_grpc_log and find the slow method",
              "Check server latency for that method at that minute before raising --remote_timeout"],
     "fix": "Alert on slow transfers before clients start timing out."},
    {"id": "unavailable", "title": "Cannot reach the cluster", "side": ACCESS,
     "find": r"\bUNAVAILABLE\b|UnknownHostException|Connection (reset|refused)",
     "means": "The connection dropped or never opened. It can be the customer's network or a restarting front end.",
     "next": ["Ask whether other builds from the same network failed in that minute",
              "Check the front end for restarts or a rollout at that time",
              "Rerun with --remote_retries=5 and --remote_local_fallback to unblock the customer"],
     "fix": "Publish a status line per region that a failing build can point to."},
    {"id": "code", "title": "The code does not compile or a test fails", "side": BUILD,
     "find": r"error: |cannot find symbol|^FAIL:|Tests? FAILED|AssertionError|\bFAILED in \d",
     "means": "The service ran the action and the action itself reported an error.",
     "next": ["Run the same target without remote execution and compare",
              "If it passes locally, look for a tool or header the action uses without declaring it"],
     "fix": "Mark these as build errors in the dashboard so they do not page anyone."},
]
UNKNOWN = {"id": "unknown", "title": "No rule fits this log", "side": "not known", "means": "Do not guess to the customer.",
           "next": ["Ask for the full output with --verbose_failures", "Ask for --remote_grpc_log and the invocation id"],
           "fix": "Add a rule once the cause is known."}
BY_ID = {r["id"]: r for r in [*RULES, UNKNOWN]}


def public(rule: dict) -> dict:
    return {k: rule[k] for k in ("id", "title", "side", "means", "next", "fix")}


def facts(text: str) -> dict:
    found = {
        "target": re.search(r"(?<![\w:])//[\w./+-]*:[\w./+-]+", text),
        "invocation": re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", text),
        "digest": re.search(r"\b[0-9a-f]{64}/\d+\b", text),
    }
    return {k: m.group(0)[:200] for k, m in found.items() if m}


def diagnose(text: str) -> dict:
    lines = text.splitlines()
    hits = []
    for rule in RULES:
        pattern = re.compile(rule["find"], re.IGNORECASE if rule["id"] == "oom" else 0)
        evidence = [{"line": n, "text": line.strip()[:300]} for n, line in enumerate(lines, 1) if pattern.search(line[:4000])][:3]
        if evidence:
            hits.append({**public(rule), "evidence": evidence})
    first = hits[0] if hits else {**public(UNKNOWN), "evidence": []}
    return {**first, "facts": facts(text), "also": [{"title": h["title"], "evidence": h["evidence"]} for h in hits[1:]], "lines": len(lines)}
