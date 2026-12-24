"""PowerShell for one wave: check, test-migrate, cut over, verify, roll back."""

from __future__ import annotations

from .model import VM


def _ps(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def script(wave: dict, vms: list[VM], targets: dict[str, str]) -> str:
    by_name = {v.name: v for v in vms}
    moving = [n for n in wave["machines"] if targets[n] == "azure-vm"]
    shares = [n for n in wave["machines"] if targets[n] == "azure-files"]
    checks = []
    for n in moving:
        ports = sorted({port for v in vms for d, port in v.flows if d == n})
        checks += [f"    @{{ Name = {_ps(n)}; Port = {p} }}" for p in ports]
    lines = [
        f"# {wave['title']}: {', '.join(wave['machines'])}",
        "# Needs Az.Migrate, Az.Compute and VMware.PowerCLI, a signed-in Connect-AzAccount and Connect-VIServer.",
        "[CmdletBinding()]",
        "param(",
        "    [Parameter(Mandatory)][ValidateSet('Test','Cutover','Verify','Rollback')][string]$Stage,",
        "    [Parameter(Mandatory)][string]$MigrateProject,",
        "    [Parameter(Mandatory)][string]$MigrateResourceGroup,",
        "    [Parameter(Mandatory)][string]$TargetResourceGroup,",
        "    [string]$TestNetworkId,",
        "    [string[]]$ApprovedGates = @()",
        ")",
        "$ErrorActionPreference = 'Stop'",
        "$Machines = @(" + ", ".join(_ps(n) for n in moving) + ")",
        "$Gates = @(" + ("" if not wave["gates"] else "\n" + ",\n".join(f"    {_ps(g)}" for g in wave["gates"]) + "\n") + ")",
        "$Checks = @(" + ("" if not checks else "\n" + "\n".join(checks) + "\n") + ")",
        "",
        "function Get-Replica([string]$Name) {",
        "    $r = Get-AzMigrateServerReplication -MachineName $Name `",
        "        -ProjectName $MigrateProject -ResourceGroupName $MigrateResourceGroup",
        "    if (-not $r) { throw \"$Name is not replicating yet\" }",
        "    $r",
        "}",
        "",
        "switch ($Stage) {",
        "    'Test' {",
        "        if (-not $TestNetworkId) { throw 'Give -TestNetworkId, an isolated virtual network' }",
        "        foreach ($m in $Machines) {",
        "            Start-AzMigrateTestMigration -TargetObjectID (Get-Replica $m).Id -TestNetworkID $TestNetworkId",
        "        }",
        "    }",
        "    'Cutover' {",
        "        $open = @($Gates | Where-Object { $_ -notin $ApprovedGates })",
        "        if ($open) { throw \"Cutover is held. Clear or approve: $($open -join ' | ')\" }",
        "        foreach ($m in $Machines) {",
        "            Start-AzMigrateServerMigration -TargetObjectID (Get-Replica $m).Id -TurnOffSourceServer",
        "        }",
        "    }",
        "    'Verify' {",
        "        $failed = @($Checks | Where-Object { -not (Test-NetConnection $_.Name -Port $_.Port).TcpTestSucceeded })",
        "        $names = ($failed | ForEach-Object { \"$($_.Name):$($_.Port)\" }) -join ', '",
        "        if ($failed) { throw \"No answer from: $names\" }",
        "    }",
        "    'Rollback' {",
        "        foreach ($m in $Machines) {",
        "            Stop-AzVM -ResourceGroupName $TargetResourceGroup -Name $m -Force",
        "            Start-VM -VM $m",
        "        }",
        "        Write-Warning ('Data written in Azure since the cutover is not on the old machines. ' +",
        "            'Copy it back before users return.')",
        "    }",
        "}",
    ]
    if shares:
        sizes = ", ".join(f"{n} ({by_name[n].disk_gb:,.0f} GB)" for n in shares)
        lines.insert(2, f"# Shares are copied separately with Azure File Sync, not by this script: {sizes}.")
    return "\n".join(lines) + "\n"
