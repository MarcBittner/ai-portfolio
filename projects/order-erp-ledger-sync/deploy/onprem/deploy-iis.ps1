<#
 Deploys Order Ledger to a Windows Server with IIS (ASP.NET Core Hosting Bundle, in-process hosting).
 Run in an elevated PowerShell:
   .\deploy-iis.ps1 -SqlConnection 'Server=SQLHOST;Database=OrderLedger;Integrated Security=True;TrustServerCertificate=True'
 -SkipIis publishes and writes web.config only (used by CI on a hosted Windows runner, which has no IIS site to manage).
#>
param(
  [string]$SqlConnection = '',
  [string]$SiteName = 'OrderLedger',
  [string]$Path = 'C:\inetpub\OrderLedger',
  [int]$Port = 8080,
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
  [switch]$SkipIis
)
$ErrorActionPreference = 'Stop'

$publish = Join-Path $env:TEMP 'orderledger-publish'
if (Test-Path $publish) { Remove-Item $publish -Recurse -Force }
dotnet publish (Join-Path $ProjectRoot 'src\OrderLedger.Api\OrderLedger.Api.csproj') -c Release -o $publish
if ($LASTEXITCODE -ne 0) { throw 'dotnet publish failed' }

$web = Join-Path $ProjectRoot 'web\dist\web\browser'
if (Test-Path $web) { Copy-Item $web (Join-Path $publish 'wwwroot') -Recurse -Force }

$store = if ($SqlConnection) { 'sqlserver' } else { 'memory' }
$webConfig = @"
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <system.webServer>
    <handlers><add name="aspNetCore" path="*" verb="*" modules="AspNetCoreModuleV2" resourceType="Unspecified" /></handlers>
    <aspNetCore processPath="dotnet" arguments=".\OrderLedger.Api.dll" stdoutLogEnabled="true" stdoutLogFile=".\logs\stdout" hostingModel="inprocess">
      <environmentVariables>
        <environmentVariable name="Store__Kind" value="$store" />
        <environmentVariable name="ConnectionStrings__Sql" value="$([System.Security.SecurityElement]::Escape($SqlConnection))" />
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
robocopy $publish $Path /MIR /NFL /NDL /NJH /NJS | Out-Null
# web.config holds the connection string: readable by administrators and the app pool only.
icacls (Join-Path $Path 'web.config') /inheritance:r /grant:r 'BUILTIN\Administrators:F' 'NT AUTHORITY\SYSTEM:F' "IIS AppPool\${SiteName}:R" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'could not restrict web.config' }
if (-not (Get-Website -Name $SiteName -ErrorAction SilentlyContinue)) {
  New-Website -Name $SiteName -PhysicalPath $Path -ApplicationPool $SiteName -Port $Port | Out-Null
}
Start-Website -Name $SiteName
$r = Invoke-WebRequest -UseBasicParsing "http://localhost:$Port/health"
Write-Host "Health: $($r.StatusCode) $($r.Content)"
