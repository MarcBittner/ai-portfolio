"""Turns a finding into a change proposal with its diff and a blast-radius check."""

from buildops.farm import Farm

BLAST_LIMIT_PCT = 25.0
CANARY = 4


def _cache(f):
    return (f"restore the binary-cache upload hook on the {f['value']} builders ({len(f['builders'])} hosts)\n"
            "  # nix-darwin / NixOS module for the pool\n"
            "- nix.settings.post-build-hook = null;\n"
            '+ nix.settings.post-build-hook = "/etc/nix/upload-to-cache";  # signs and pushes to the cache bucket\n'
            f"  hit rate {f['hit_pct']}% here against {f['baseline_pct']}% on the other pools")


def _scale(f):
    k = len(f["builders"])
    return (f"raise capacity of the {f['value']} pool\n"
            f"  # terraform: modules/builders/{f['value']}.tf\n"
            f"- desired_capacity = {k}\n+ desired_capacity = {k + 4}\n"
            "  # nixos: nix.settings\n- max-jobs = 4;\n+ max-jobs = 6;\n"
            f"  p95 queue wait {f['p95_wait']} min against a {f['baseline_p95']} min median elsewhere")


def _gc(f):
    return (f"enable store garbage collection on the {f['value']} builders and free space now\n"
            "- nix.gc.automatic = false;\n+ nix.gc.automatic = true;\n"
            '+ nix.gc.options = "--delete-older-than 3d";\n'
            "+ nix.settings.min-free = 20 * 1024 * 1024 * 1024;  # collect when free space drops below 20 GiB\n"
            "+ nix.settings.max-free = 60 * 1024 * 1024 * 1024;")


def _hash(f):
    return (f"repin the source hash for {f['value']} and drop the stale fixed-output path on {len(f['builders'])} "
            "builders\n"
            f"  # pkgs/{f['value']}/default.nix\n"
            '- hash = "sha256-<old>";\n+ hash = "sha256-<recomputed with nix-prefetch-url>";\n'
            "  nix-store --delete <stale source path>   # on each affected builder")


def _drain(f):
    return (f"drain builder {f['value']} and reprovision it\n"
            f"- ssh-ng://{f['value']} <system> 4 1   # /etc/nix/machines\n"
            f"+ # {f['value']} drained: max-jobs 0 until reprovisioned\n"
            f"  tailscale up --force-reauth   # on {f['value']}, then re-run the host's NixOS switch")


PLAYBOOK = {
    "LOW_CACHE_HIT": ("restore_cache_push", "Restore the binary-cache upload hook", _cache),
    "QUEUE_SATURATION": ("scale_pool", "Add builder capacity to the pool", _scale),
    "NO_SPACE_ON_DEVICE": ("enable_store_gc", "Enable store garbage collection", _gc),
    "FOD_HASH_MISMATCH": ("repin_source_hash", "Repin the source hash", _hash),
    "SSH_CONNECTION_RESET": ("drain_and_reprovision", "Drain and reprovision the builder", _drain),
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
