<#
Checks every schedule export in a folder and writes <name>.findings.csv beside each one.
  ./Check-Exports.ps1 -Folder C:\exports -Url http://localhost:8080
Exit code 1 when any file has findings, was refused, or had a rule that could not run.
#>
param(
    [Parameter(Mandatory)][string]$Folder,
    [string]$Url = "http://localhost:8080"
)
$ErrorActionPreference = "Stop"
$bad = $false
$files = Get-ChildItem -Path $Folder -File | Where-Object { $_.Extension -in ".csv", ".txt" -and $_.Name -notlike "*.findings.csv" }
if (-not $files) { throw "No .csv or .txt export in $Folder" }
foreach ($file in $files) {
    $body = @{ csv = [string](Get-Content -Path $file.FullName -Raw) } | ConvertTo-Json
    try {
        $result = Invoke-RestMethod -Method Post -Uri "$Url/api/check" -ContentType "application/json; charset=utf-8" -Body $body
    } catch {
        $why = if ($_.ErrorDetails.Message) { ($_.ErrorDetails.Message | ConvertFrom-Json).error } else { $_.Exception.Message }
        Write-Output "$($file.Name): $why"
        $bad = $true
        continue
    }
    $report = Join-Path $file.DirectoryName "$($file.BaseName).findings.csv"
    $result.findings | Select-Object rule, elementId, category, level, problem | Export-Csv -Path $report
    Write-Output "$($file.Name): $($result.elements) elements, $($result.findings.Count) findings"
    $result.notRun | ForEach-Object { Write-Output "  not run: $_" }
    if ($result.findings.Count -or $result.notRun.Count) { $bad = $true }
}
exit [int]$bad
