"""Turns a finding into a change proposal with its diff and a blast-radius check."""

from runnerfarm.farm import Farm

BLAST_LIMIT_PCT = 25.0
CANARY = 4


def _cache(f):
    return (f"restore the shared layer cache on the {f['value']} runners ({len(f['builders'])} hosts)\n"
            "  # puppet hiera: role/ci_runner.yaml\n"
            "- profile::ci_runner::buildkit_cache_export: false\n"
            "+ profile::ci_runner::buildkit_cache_export: true\n"
            "+ profile::ci_runner::buildkit_cache_ref: 'registry.internal/ci-cache'\n"
            f"  hit rate {f['hit_pct']}% here against {f['baseline_pct']}% on the other pools")


def _scale(f):
    k = len(f["builders"])
    return (f"add runner capacity to the {f['value']} pool\n"
            "  # puppet hiera: pool membership (spare bare-metal hosts reimaged with Debian)\n"
            f"- profile::ci_runner::pool_size: {k}\n+ profile::ci_runner::pool_size: {k + 4}\n"
            "  # jobs per host\n- profile::ci_runner::concurrent: 4\n+ profile::ci_runner::concurrent: 6\n"
            f"  p95 queue wait {f['p95_wait']} min against a {f['baseline_p95']} min median elsewhere")


def _gc(f):
    return (f"schedule Docker pruning on the {f['value']} runners and free space now\n"
            "  # puppet: modules/profile/manifests/ci_runner.pp\n"
            "+ systemd::timer::job { 'docker-prune':\n"
            "+   command  => '/usr/bin/docker system prune --all --force --filter until=72h',\n"
            "+   interval => { 'start' => 'OnUnitActiveSec', 'interval' => '6h' },\n"
            "+ }")


def _repin(f):
    return (f"repin the base image of {f['value']}: the pinned digest was removed from the registry\n"
            f"  # {f['value']}/Dockerfile\n"
            "- FROM registry.internal/debian-base@sha256:<removed digest>\n"
            "+ FROM registry.internal/debian-base@sha256:<current digest, after the security rebuild>\n"
            f"  affects jobs on {len(f['builders'])} runners")


def _drain(f):
    return (f"drain runner {f['value']} and renew its certificates\n"
            f"  kubectl cordon {f['value']}   # or pause the runner on bare metal\n"
            "  apt-get install --only-upgrade ca-certificates\n"
            "  puppet agent --test            # re-issues the runner's client certificate\n"
            "  openssl s_client -connect registry.internal:443 -verify_return_error   # must pass before uncordon")


PLAYBOOK = {
    "LOW_CACHE_HIT": ("restore_layer_cache", "Restore the shared layer cache", _cache),
    "QUEUE_SATURATION": ("add_runners", "Add runners to the pool", _scale),
    "NO_SPACE_ON_DEVICE": ("schedule_docker_prune", "Schedule Docker pruning", _gc),
    "MANIFEST_UNKNOWN": ("repin_base_image", "Repin the base image", _repin),
    "TLS_HANDSHAKE_FAILED": ("drain_and_rotate_certs", "Drain the runner and renew certificates", _drain),
}


def blast(scope: list[str], total: int) -> dict:
    pct = round(100 * len(scope) / total, 1)
    over = pct > BLAST_LIMIT_PCT
    return {"builders": len(scope), "pct": pct, "limit_pct": BLAST_LIMIT_PCT, "blocked": over,
            "reason": (f"{len(scope)} of {total} runners is {pct}%, above the {BLAST_LIMIT_PCT:g}% limit; "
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
