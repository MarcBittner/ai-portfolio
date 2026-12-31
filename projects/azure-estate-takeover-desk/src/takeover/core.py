"""Rules that turn a server list into risks, waves, gates and Terraform text. No network, no storage."""

OLD_OS = {
    "Windows Server 2012 R2": (30, "out of support since October 2023"),
    "CentOS 7": (30, "out of support since June 2024"),
    "Windows Server 2016": (15, "extended support ends January 2027"),
    "Windows Server 2019": (0, ""),
    "Windows Server 2022": (0, ""),
    "Ubuntu 22.04": (0, ""),
}
TARGETS = {
    "iis": ("Azure App Service (Windows)", "IIS site; check first for registry, COM or local-disk use, else stay on a VM"),
    "windows-service": ("Azure VM (Windows)", "a Windows service moves as it is; rebuild later"),
    "sql": ("Azure SQL Managed Instance", "closest to a full SQL Server; Azure SQL Database if no instance features are used"),
    "file-share": ("Azure Files", "a managed SMB share"),
    "linux-app": ("Azure Container Apps", "package in Docker, image in Azure Container Registry"),
    "build-agent": ("Azure VM (Linux), self-hosted agent", "keeps the pipeline's tools"),
}
MAX_RESTORE_DAYS, MIN_CERT_DAYS = 90, 30


def _risk(s, dependents):
    points, why = OLD_OS[s["os"]]
    out = [(points, f"{s['os']}: {why}")] if points else []
    if s["admin_open"]:
        out.append((25, "admin port open to the internet"))
    if s["restore_days"] is None:
        out.append((25, "restore never tested"))
    elif s["restore_days"] > MAX_RESTORE_DAYS:
        out.append((15, f"last restore test {s['restore_days']} days ago"))
    if s["cert_days"] is not None and s["cert_days"] < MIN_CERT_DAYS:
        out.append((20, f"certificate expires in {s['cert_days']} days"))
    if s["patch_days"] > 60:
        out.append((15, f"not patched for {s['patch_days']} days"))
    if not s["documented"]:
        out.append((10, "no documentation"))
    if out and dependents:
        out.append((5 * len(dependents), "needed by " + ", ".join(dependents)))
    return {"name": s["name"], "score": sum(p for p, _ in out), "reasons": [t for _, t in out]}


def _blockers(s, names):
    out = []
    if s["restore_days"] is None or s["restore_days"] > MAX_RESTORE_DAYS:
        out.append(f"{s['name']}: no restore test in the last {MAX_RESTORE_DAYS} days")
    if not s["rollback"]:
        out.append(f"{s['name']}: rollback not written and tried")
    if s["cert_days"] is not None and s["cert_days"] < MIN_CERT_DAYS:
        out.append(f"{s['name']}: certificate expires in {s['cert_days']} days")
    out += [f"{s['name']}: depends on {d}, which is not in the list" for d in s["depends"] if d not in names]
    return out


def _target(s):
    target, why = TARGETS[s["role"]]
    return {"name": s["name"], "target": target, "why": why}


def plan(servers):
    by = {s["name"]: s for s in servers}
    left, done, groups = dict(by), set(), []
    while left:
        ready = sorted(n for n, s in left.items() if all(d in done or d not in by for d in s["depends"]))
        loop = not ready
        ready = ready or sorted(left)
        groups.append((ready, loop))
        done |= set(ready)
        for n in ready:
            del left[n]
    waves, held = [], None
    for number, (names, loop) in enumerate(groups, 1):
        blockers = [b for n in names for b in _blockers(by[n], by)]
        if loop:
            blockers.append("dependency loop among or behind these servers: break it before ordering them")
        if held:
            blockers.append(f"wave {held} is not ready and goes first")
        elif blockers:
            held = number
        waves.append({"wave": number, "servers": names, "go": not blockers, "blockers": blockers,
                      "targets": [_target(by[n]) for n in names],
                      "runbook": _runbook(number, [by[n] for n in names])})
    risks = [_risk(s, sorted(x["name"] for x in servers if s["name"] in x["depends"])) for s in servers]
    return {"risks": sorted(risks, key=lambda r: (-r["score"], r["name"])), "waves": waves}


def _runbook(number, servers):
    lines = [f"# Wave {number}: " + ", ".join(s["name"] for s in servers), "# Draft. Review it and try it on a copy first."]
    for s in servers:
        n, windows = s["name"], s["os"].startswith("Windows")
        lines += ["", f"## {n}: before"]
        if windows:
            run = f"Invoke-Command -ComputerName {n}"
            lines.append(run + " { Get-Service | Where-Object Status -eq Running; Get-ScheduledTask }")
            if s["role"] == "iis":
                lines.append(run + " { Import-Module WebAdministration; Get-Website; Get-ChildItem Cert:\\LocalMachine\\My }")
        else:
            lines.append(f"ssh {n} 'systemctl list-units --type=service --state=running; ss -tlnp; crontab -l'")
        lines += ["Restore the last backup to a test machine and open the application on it.",
                  f"## {n}: cutover", "Stop writes, copy the last changes, compare row or file counts, lower then switch DNS.",
                  f"## {n}: rollback (if the check fails within the agreed window)",
                  f"Point DNS back to the old {n}, start its services, copy back anything written after the switch."]
    return "\n".join(lines)


def terraform(servers):
    out = ['terraform {', '  required_version = ">= 1.5"', '  required_providers {',
           '    azurerm = { source = "hashicorp/azurerm", version = "~> 4.0" }', '  }',
           '  # The azurerm backend locks the state with a blob lease.', '  backend "azurerm" {',
           '    resource_group_name  = "rg-tfstate"', '    storage_account_name = "exampletfstate"',
           '    container_name       = "tfstate"', '    key                  = "takeover.tfstate"', '  }', '}', '',
           'provider "azurerm" {', '  features {}', '  subscription_id = "00000000-0000-0000-0000-000000000000"', '}']
    group = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-inherited"
    vms = group + "/providers/Microsoft.Compute/virtualMachines"
    for s in servers:
        if not s["in_azure"]:
            continue
        kind = "windows" if s["os"].startswith("Windows") else "linux"
        label = s["name"].replace("-", "_").replace(".", "_")
        if not label[0].isalpha():
            label = "vm_" + label
        out += ["", "import {", f"  to = azurerm_{kind}_virtual_machine.{label}",
                f'  id = "{vms}/{s["name"]}"',
                "}"]
    out += ["", "# Then: terraform init && terraform plan -generate-config-out=generated.tf",
            "# Read generated.tf; apply only a plan that shows imports and no changes."]
    return "\n".join(out)


def drift(declared, live):
    out = []
    for res in sorted(set(declared) | set(live)):
        a, b = declared.get(res, {}), live.get(res, {})
        for key in sorted(set(a) | set(b)):
            if a.get(key) != b.get(key):
                kind = "missing" if key not in b else "added by hand" if key not in a else "changed"
                out.append({"resource": res, "setting": key, "code": a.get(key), "live": b.get(key), "kind": kind})
    return out
