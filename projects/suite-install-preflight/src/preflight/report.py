from .model import Environment

SCRIPT = """#!/usr/bin/env bash
# Read-only checks. Run while signed in with oc to the target cluster.
# Usage: ./preflight-checks.sh SUITE_DOMAIN
set -euo pipefail
domain=${1:?give the suite domain, for example suite.example.com}

echo "== cluster version";  oc get clusterversion
echo "== workers";          oc get nodes -l node-role.kubernetes.io/worker -o wide
echo "== zones";            oc get nodes -L topology.kubernetes.io/zone
echo "== storage classes";  oc get storageclass
echo "== unhealthy operators"; oc get clusteroperators | awk 'NR==1 || $3!="True" || $5=="True"'
echo "== pods not running"; oc get pods -A --field-selector=status.phase!=Running,status.phase!=Succeeded
echo "== wildcard DNS";     getent hosts "preflight-check.$domain" || echo "NOT RESOLVING"
echo "== certificate end date"
echo | openssl s_client -connect "admin.$domain:443" -servername "admin.$domain" 2>/dev/null \\
  | openssl x509 -noout -enddate || echo "no certificate served yet"
"""


def design(env: Environment, result: dict) -> str:
    cap = result["capacity"]
    lines = [
        "# Readiness note (sample data, sample rules)",
        "",
        f"Verdict: {'GO' if result['go'] else 'NO-GO'}, {result['blocks']} blocker(s), {result['warns']} warning(s).",
        f"Target: {env.platform}, OpenShift {env.ocp}, {', '.join(env.apps)}, {env.users} users, "
        f"database {env.database}, starting from {env.source}.",
        "",
        "## Sizing",
        f"Needed {cap['need_vcpu']} vCPU / {cap['need_ram_gb']} GB; available with one worker down "
        f"{cap['have_vcpu']} vCPU / {cap['have_ram_gb']} GB; workers of this size needed: {cap['workers_needed']}.",
        "",
        "## Findings",
    ]
    lines += [f"- [{f['level']}] {f['area']}: {f['found']} Fix: {f['fix']}" for f in result["findings"]] or ["- none"]
    lines += ["", "## Plan"]
    lines += [f"{n}. {s['step']}: {s['do']} Gate: {s['gate']} Rollback: {s['rollback']}"
              for n, s in enumerate(result["plan"], 1)]
    return "\n".join(lines) + "\n"
