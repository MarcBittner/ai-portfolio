$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'Sandbox.psm1') -DisableNameChecking

while ($null -ne ($line = [Console]::In.ReadLine())) {
    try {
        $request = $line | ConvertFrom-Json -AsHashtable
        if ($request.ticket -notmatch '^[a-z-]+$' -or $request.action -notin 'check', 'fix') { throw 'unknown script' }
        $global:Tenant = $request.environment
        $path = Join-Path $PSScriptRoot "tickets/$($request.ticket).$($request.action).ps1"
        $results = @(& $path)
        $reply = @{ ok = $true; results = $results; environment = $global:Tenant }
    }
    catch {
        $reply = @{ ok = $false; error = "$_" }
    }
    [Console]::Out.WriteLine('@@result@@' + (ConvertTo-Json -InputObject $reply -Depth 12 -Compress))
}
