"""Turns a finding into a change proposal with its diff and a blast-radius check."""

from buildops.farm import Farm

BLAST_LIMIT_PCT = 25.0
CANARY = 4


def _cache(f):
    return (f"restore the shared derived-data and shader cache upload on the {f['value']} agents ({len(f['builders'])} hosts)\n"
            "  # puppet: modules/buildagent/manifests/ddc.pp (Windows agents use the PowerShell variant below)\n"
            "- $ddc_upload = false\n"
            "+ $ddc_upload = true   # cooked content and compiled shaders are pushed to the shared cache\n"
            "  # Bash (Linux agents): export UE_SharedDataCachePath=/mnt/ddc && systemctl restart jenkins-agent\n"
            "  # PowerShell (Windows agents): [Environment]::SetEnvironmentVariable('UE-SharedDataCachePath','\\\\ddc\\share','Machine')\n"
            f"  hit rate {f['hit_pct']}% here against {f['baseline_pct']}% on the other pools")


def _scale(f):
    k = len(f["builders"])
    return (f"raise capacity of the {f['value']} Jenkins agent pool\n"
            f"  # terraform: modules/agents/{f['value']}.tf\n"
            f"- desired_capacity = {k}\n+ desired_capacity = {k + 4}\n"
            "  # jenkins: node labels and executors\n- numExecutors: 4\n+ numExecutors: 6\n"
            f"  p95 queue wait {f['p95_wait']} min against a {f['baseline_p95']} min median elsewhere")


def _gc(f):
    return (f"clean the Perforce workspaces and build output on the {f['value']} agents and cap their growth\n"
            "  # puppet: modules/buildagent/manifests/cleanup.pp\n"
            "- $workspace_clean = 'never'\n+ $workspace_clean = 'nightly'   # p4 clean + remove intermediates older than 3 days\n"
            "+ $min_free_gb = 200   # take the agent offline in Jenkins below this\n"
            "  # PowerShell (Windows): Get-ChildItem D:\\ws -Directory | Where LastWriteTime -lt (Get-Date).AddDays(-3) | Remove-Item -Recurse -Force\n"
            "  # Bash (Linux): find /data/ws -maxdepth 1 -mtime +3 -exec rm -rf {} +")


def _hash(f):
    return (f"fix or revert the changelist that broke the link of {f['value']} on {len(f['builders'])} agents\n"
            f"  # perforce: p4 changes -m5 //depot/main/{f['value']}/...   # suspect changelist\n"
            f"- extern \"C\" void {f['value']}_Init();   # declared, no longer exported\n"
            f"+ extern \"C\" __declspec(dllexport) void {f['value']}_Init();\n"
            "  # or: p4 undo @=<changelist>, then re-run the pipeline on one agent first")


def _drain(f):
    return (f"take agent {f['value']} offline and re-image it\n"
            f"- jenkins node {f['value']}: online, executors 4\n"
            f"+ jenkins node {f['value']}: offline (agent channel keeps dropping), executors 0\n"
            f"  puppet agent --test --noop   # on {f['value']}: check drift, then re-image from the golden image")


PLAYBOOK = {
    "LOW_CACHE_HIT": ("restore_cache_push", "Restore the binary-cache upload hook", _cache),
    "QUEUE_SATURATION": ("scale_pool", "Add builder capacity to the pool", _scale),
    "DISK_FULL_WORKSPACE": ("enable_store_gc", "Enable store garbage collection", _gc),
    "LNK2019_UNRESOLVED_EXTERNAL": ("fix_or_revert_changelist", "Repin the source hash", _hash),
    "AGENT_DISCONNECT": ("drain_and_reimage", "Drain and reprovision the builder", _drain),
}


def blast(scope: list[str], total: int) -> dict:
    pct = round(100 * len(scope) / total, 1)
    over = pct > BLAST_LIMIT_PCT
    return {"builders": len(scope), "pct": pct, "limit_pct": BLAST_LIMIT_PCT, "blocked": over,
            "reason": (f"{len(scope)} of {total} builders is {pct}%, above the {BLAST_LIMIT_PCT:g}% limit; "
                       f"narrow it to a canary first") if over else ""}


def propose(f: dict, farm: Farm) -> dict | None:
    entry = PLAYBOOK.get(f["error"])
    if not entry:
        return None
    action, title, diff = entry
    scope = f["builders"]
    return {"id": "p:" + f["id"], "finding": f["id"], "action": action, "title": title, "diff": diff(f),
            "scope": scope, "blast": blast(scope, len(farm.builders)), "status": "proposed"}


def canary(p: dict, total: int) -> dict:
    scope = p["scope"][:CANARY]
    return {**p, "id": p["id"] + ":canary", "title": p["title"] + f" (canary, first {len(scope)})",
            "scope": scope, "blast": blast(scope, total), "status": "proposed", "parent": p["id"]}
