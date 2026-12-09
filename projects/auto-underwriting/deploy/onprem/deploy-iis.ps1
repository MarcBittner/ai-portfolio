<#
 Deploys Auto Underwriting to a Windows Server with IIS (ASP.NET Core Hosting Bundle, in-process hosting).
 Run in an elevated PowerShell:
   .\deploy-iis.ps1 -SqlConnection 'Server=SQLHOST;Database=Underwriting;Integrated Security=True;TrustServerCertificate=True'
 -PiiPepper is the secret key for SSN hashes. When omitted, the deployed one is kept, or a random one is made.
 -SkipIis publishes and writes web.config only (used by CI on a hosted Windows runner, which has no IIS site to manage).
#>
param(
  [string]$SqlConnection = '',
  [string]$PiiPepper = '',
  [string]$SiteName = 'Underwriting',
  [string]$Path = 'C:\inetpub\Underwriting',
  [int]$Port = 8080,
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
  [switch]$SkipIis
)
$ErrorActionPreference = 'Stop'

$publish = Join-Path $env:TEMP 'underwriting-publish'
if (Test-Path $publish) { Remove-Item $publish -Recurse -Force }
dotnet publish (Join-Path $ProjectRoot 'src\Underwriting.Api\Underwriting.Api.csproj') -c Release -o $publish
if ($LASTEXITCODE -ne 0) { throw 'dotnet publish failed' }

$web = Join-Path $ProjectRoot 'web\dist\web\browser'
if (Test-Path $web) { Copy-Item $web (Join-Path $publish 'wwwroot') -Recurse -Force }

# A new pepper would orphan every stored SSN hash, so a redeploy keeps the old one.
$deployed = Join-Path $Path 'web.config'
if (-not $PiiPepper -and (Test-Path $deployed)) {
  $node = ([xml](Get-Content $deployed -Raw)).SelectSingleNode("//environmentVariable[@name='Pii__Pepper']")
  if ($node) { $PiiPepper = $node.value }
}
if (-not $PiiPepper) {
  $bytes = New-Object byte[] 32
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $PiiPepper = [Convert]::ToBase64String($bytes)
}

$store = if ($SqlConnection) { 'sqlserver' } else { 'memory' }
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
# web.config holds the connection string and pepper: readable by administrators and the app pool only.
icacls (Join-Path $Path 'web.config') /inheritance:r /grant:r 'BUILTIN\Administrators:F' 'NT AUTHORITY\SYSTEM:F' "IIS AppPool\${SiteName}:R" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'could not restrict web.config' }
Remove-Item $publish -Recurse -Force
if (-not (Get-Website -Name $SiteName -ErrorAction SilentlyContinue)) {
  New-Website -Name $SiteName -PhysicalPath $Path -ApplicationPool $SiteName -Port $Port | Out-Null
}
Start-Website -Name $SiteName
$r = Invoke-WebRequest -UseBasicParsing "http://localhost:$Port/health"
Write-Host "Health: $($r.StatusCode) $($r.Content)"
