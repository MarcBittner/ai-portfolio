<#
 Deploys Auto Underwriting to a Windows Server with IIS (ASP.NET Core Hosting Bundle, in-process hosting).
 Run in an elevated PowerShell:
   .\deploy-iis.ps1 -SqlConnection 'Server=SQLHOST;Database=Underwriting;Integrated Security=True;TrustServerCertificate=True'
 -PiiPepper is the secret key for SSN hashes. When omitted, the deployed one is kept, or a random one is made.
 -NoMigrate is for a restricted database login (deploy\sql\least-privilege.sql). -Migrate turns schema migration back on.
 A redeploy keeps the connection string and -NoMigrate. The demo is always off: its controls are anonymous and destructive.
 -SkipIis publishes and writes web.config only (used by CI on a hosted Windows runner, which has no IIS site to manage).
#>
param(
  [string]$SqlConnection = '',
  [string]$PiiPepper = '',
  [switch]$NoMigrate,
  [switch]$Migrate,
  [string]$SiteName = 'Underwriting',
  [string]$Path = 'C:\inetpub\Underwriting',
  [int]$Port = 8080,
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
  [switch]$SkipIis
)
$ErrorActionPreference = 'Stop'
if ($Migrate -and $NoMigrate) { throw 'use -Migrate or -NoMigrate, not both' }

$publish = Join-Path $env:TEMP 'underwriting-publish'
if (Test-Path $publish) { Remove-Item $publish -Recurse -Force }
dotnet publish (Join-Path $ProjectRoot 'src\Underwriting.Api\Underwriting.Api.csproj') -c Release -o $publish
if ($LASTEXITCODE -ne 0) { throw 'dotnet publish failed' }

$web = Join-Path $ProjectRoot 'web\dist\web\browser'
if (Test-Path $web) {
  $wwwroot = Join-Path $publish 'wwwroot'
  if (Test-Path $wwwroot) { Remove-Item $wwwroot -Recurse -Force }
  Copy-Item $web $wwwroot -Recurse
} else {
  Write-Warning "$web not found: deploying without the UI. Build the web app first."
}

# A new pepper would orphan every stored SSN hash, so a redeploy keeps the old one.
$deployed = Join-Path $Path 'web.config'
if (Test-Path $deployed) {
  $old = [xml](Get-Content $deployed -Raw)
  function Get-Kept($name) { $old.SelectSingleNode("//environmentVariable[@name='$name']").value }
  if (-not $PiiPepper) { $PiiPepper = Get-Kept 'Pii__Pepper' }
  if (-not $SqlConnection) { $SqlConnection = Get-Kept 'ConnectionStrings__Sql' }
  if (-not $Migrate -and (Get-Kept 'Db__Migrate') -eq 'false') { $NoMigrate = $true }
}
if (-not $PiiPepper) {
  $bytes = New-Object byte[] 32
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $PiiPepper = [Convert]::ToBase64String($bytes)
}

$store = if ($SqlConnection) { 'sqlserver' } else { 'memory' }
# Not $migrate: names are case-insensitive, so that would be the -Migrate switch.
$migrateValue = if ($NoMigrate) { 'false' } else { 'true' }
$webConfig = @"
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <system.webServer>
    <handlers><add name="aspNetCore" path="*" verb="*" modules="AspNetCoreModuleV2" resourceType="Unspecified" /></handlers>
    <aspNetCore processPath="dotnet" arguments=".\Underwriting.Api.dll" stdoutLogEnabled="true" stdoutLogFile=".\logs\stdout" hostingModel="inprocess">
      <environmentVariables>
        <environmentVariable name="Store__Kind" value="$store" />
        <environmentVariable name="ConnectionStrings__Sql" value="$([System.Security.SecurityElement]::Escape($SqlConnection))" />
        <environmentVariable name="Pii__Pepper" value="$([System.Security.SecurityElement]::Escape($PiiPepper))" />
        <environmentVariable name="Demo__Enabled" value="false" />
        <environmentVariable name="Db__Migrate" value="$migrateValue" />
      </environmentVariables>
    </aspNetCore>
  </system.webServer>
</configuration>
"@
Set-Content -Path (Join-Path $publish 'web.config') -Value $webConfig -Encoding UTF8

if ($SkipIis) { Write-Host "Published to $publish (store=$store); IIS step skipped"; exit 0 }

Import-Module WebAdministration
New-Item -ItemType Directory -Force -Path $Path, (Join-Path $Path 'logs') | Out-Null
if (Get-Website -Name $SiteName -ErrorAction SilentlyContinue) { Stop-Website -Name $SiteName }
if (-not (Test-Path "IIS:\AppPools\$SiteName")) { New-WebAppPool -Name $SiteName | Out-Null }
Set-ItemProperty "IIS:\AppPools\$SiteName" -Name managedRuntimeVersion -Value ''
# Stopping the site leaves the worker process running, with the old DLLs locked.
if ((Get-WebAppPoolState -Name $SiteName).Value -ne 'Stopped') { Stop-WebAppPool -Name $SiteName }
for ($i = 0; $i -lt 30 -and (Get-WebAppPoolState -Name $SiteName).Value -ne 'Stopped'; $i++) { Start-Sleep 1 }
robocopy $publish $Path /MIR /XD (Join-Path $Path 'logs') /R:3 /W:5 /NFL /NDL /NJH /NJS | Out-Null
# robocopy: 0-7 are success, 8 and up mean files were not copied.
if ($LASTEXITCODE -ge 8) { throw "robocopy failed with exit code $LASTEXITCODE" }
# web.config holds the connection string and pepper: readable by administrators and the app pool only.
icacls (Join-Path $Path 'web.config') /inheritance:r /grant:r 'BUILTIN\Administrators:F' 'NT AUTHORITY\SYSTEM:F' "IIS AppPool\${SiteName}:R" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'could not restrict web.config' }
Remove-Item $publish -Recurse -Force
if (-not (Get-Website -Name $SiteName -ErrorAction SilentlyContinue)) {
  New-Website -Name $SiteName -PhysicalPath $Path -ApplicationPool $SiteName -Port $Port | Out-Null
}
Start-WebAppPool -Name $SiteName
Start-Website -Name $SiteName
$r = Invoke-WebRequest -UseBasicParsing "http://localhost:$Port/health"
Write-Host "Health: $($r.StatusCode) $($r.Content)"
