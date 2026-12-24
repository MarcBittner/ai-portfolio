import { covers, EEEU, EVERYONE, NO_COPILOT, type Grant, type Site, type Tenant } from "./tenant";
import { describe, type Action } from "./actions";

/** PowerShell ends a single-quoted string at any of these four quote characters, not only at the plain one. */
export const q = (s: string) => `'${s.replace(/[\u0000-\u001f]/g, " ").replace(/['\u2018\u2019\u201a\u201b]/g, "$&$&")}'`;

export function script(t: Tenant, actions: Action[]): string {
  const site = (a: Action) => t.sites.find((s) => s.name === a.site)!;
  const server = (s: Site, path: string) => decodeURIComponent(new URL(s.url).pathname).replace(/\/$/, "") + path;
  const listOf = (s: string, scope: string) => t.files.find((f) => f.site === s && covers(scope, f.path))?.list ?? "Documents";
  const isFile = (s: string, path: string) => t.files.find((f) => f.site === s && f.path === path);
  const isPerson = new Map(t.people.map((p) => [p.name, p.email]));
  const login = (p: string) =>
    p === EEEU ? "$AllStaffLogin" : p === EVERYONE ? "'c:0(.s|true'"
      : isPerson.has(p) ? q(`i:0#.f|membership|${isPerson.get(p)}`) : `(Get-GroupLogin ${q(p)})`;

  const role = (s: string, scope: string, principal: string, name: string, verb: "AddRole" | "RemoveRole") => {
    const tail = `-User ${login(principal)} -${verb} ${q(name)}`, file = isFile(s, scope), list = q(listOf(s, scope));
    if (scope === "/") return `Set-PnPWebPermission ${tail}`;
    if (file) return `Set-PnPListItemPermission -List ${list} -Identity ${file.itemId} ${tail}`;
    if (scope.split("/").length === 2) return `Set-PnPListPermission -Identity ${list} ${tail}`;
    return `Set-PnPFolderPermission -List ${list} -Identity ${q(server(t.sites.find((x) => x.name === s)!, scope))} ${tail}`;
  };
  const labelId = (name: string) => (name ? `$LabelIds[${q(name)}]` : "''");
  const setLabel = (a: { site: string; path: string }, s: Site, name: string) =>
    `Add-PnPFileSensitivityLabel -Identity ${q(server(s, a.path))} -SensitivityLabelId ${labelId(name)} -AssignmentMethod Privileged -JustificationText 'Copilot rollout change'`;
  const removeLink = (s: Site, g: Grant) => isFile(s.name, g.scope)
    ? `Remove-PnPFileSharingLink -FileUrl ${q(server(s, g.scope))} -Identity ${q(g.linkId)} -Force`
    : `Remove-PnPFolderSharingLink -Folder ${q(server(s, g.scope))} -Identity ${q(g.linkId)} -Force`;

  const pair = (a: Action): [string, string] => {
    const s = site(a), url = q(s.url);
    switch (a.type) {
      case "grant": return [role(a.site, a.scope, a.principal, a.role, "AddRole"), role(a.site, a.scope, a.principal, a.role, "RemoveRole")];
      case "revoke": return a.grant.via
        ? [`Remove-PnPGroupMember -Group ${q(a.grant.via)} -LoginName ${login(a.grant.principal)}`, `Add-PnPGroupMember -Group ${q(a.grant.via)} -LoginName ${login(a.grant.principal)}`]
        : [role(a.site, a.grant.scope, a.grant.principal, a.grant.role, "RemoveRole"), role(a.site, a.grant.scope, a.grant.principal, a.grant.role, "AddRole")];
      case "hide": return [`Set-SPOSite -Identity ${url} -RestrictContentOrgWideSearch $true`, `Set-SPOSite -Identity ${url} -RestrictContentOrgWideSearch $false`];
      case "restrict": return [
        `Set-SPOSite -Identity ${url} -RestrictedAccessControl $true; Set-SPOSite -Identity ${url} -AddRestrictedAccessControlGroups (Get-GroupId ${q(a.group)})`,
        `Set-SPOSite -Identity ${url} -ClearRestrictedAccessControl`];
      case "label": return [setLabel(a, s, NO_COPILOT), setLabel(a, s, a.old)];
      case "unlink": return [removeLink(s, a.grant),
        [`Write-Warning 'The old link address stays dead. The people who used it get direct access instead.'`,
          ...a.grant.redeemed.map((p) => role(a.site, a.grant.scope, p, "Read", "AddRole"))].join("; ")];
    }
  };

  const labels = [...new Set(actions.flatMap((a) => (a.type === "label" ? [NO_COPILOT, a.old] : [])).filter(Boolean))];
  const spo = actions.some((a) => a.type === "hide" || a.type === "restrict");
  const steps = actions.map((a) => {
    const [go, back] = pair(a);
    return `  @{ Site = ${q(site(a).url)}; TwoCalls = $${a.type === "restrict"}; Text = ${q(describe(a))}\n     Do   = { ${go} }\n     Undo = { ${back} } }`;
  });
  return `#Requires -Version 7.4
# Read this file before you run it, and run it with -WhatIf first.
# Needs PnP.PowerShell${spo ? ", Microsoft.Online.SharePoint.PowerShell" : ""}${labels.length ? ", ExchangeOnlineManagement" : ""}. Groups are looked up as Entra security groups.
# Example: ./site-access-change.ps1 -AdminUrl https://YOURTENANT-admin.sharepoint.com -TenantId GUID -ClientId GUID${labels.length ? ` -LabelIds @{ ${labels.map((l) => `${q(l)} = 'GUID'`).join("; ")} }` : ""} -WhatIf
# A step that fails undoes the steps before it, newest first. -Rollback undoes the whole change.
[CmdletBinding(SupportsShouldProcess)]
param(
  [Parameter(Mandatory)][string]$AdminUrl,
  [Parameter(Mandatory)][guid]$TenantId,
  [Parameter(Mandatory)][guid]$ClientId,
  [hashtable]$LabelIds = @{},
  [switch]$Rollback
)
$ErrorActionPreference = 'Stop'
$AllStaffLogin = "c:0-.f|rolemanager|spo-grid-all-users/$TenantId"
function Get-GroupId([string]$Name) {
  $g = @(Get-PnPEntraIDGroup -Identity $Name)
  if ($g.Count -ne 1) { throw "Expected one group named '$Name', found $($g.Count)." }
  $g[0].Id
}
function Get-GroupLogin([string]$Name) { "c:0t.c|tenant|$(Get-GroupId $Name)" }

$steps = @(
${steps.join("\n")}
)
${labels.length ? `
foreach ($name in ${labels.map(q).join(", ")}) {
  if (-not $LabelIds[$name]) { throw "Pass the id of label '$name' in -LabelIds." }
}
if (-not $Rollback -and $PSCmdlet.ShouldProcess('Purview', 'Make sure Copilot is blocked from the label')) {
  Connect-IPPSSession
  $policy = 'Copilot: block the No Copilot label'
  if (-not (Get-DlpCompliancePolicy | Where-Object Name -eq $policy)) {
    $where = ConvertTo-Json -Depth 10 -InputObject @(@{ Workload = 'Applications'; Location = '470f2276-e011-4e9d-a6ec-20768be3a4b0'; Inclusions = @(@{ Type = 'Tenant'; Identity = 'All' }) })
    $rule = ConvertTo-Json -Depth 20 -InputObject @{ Version = '1.0'; Condition = @{ Operator = 'And'; SubConditions = @(@{ ConditionName = 'ContentContainsSensitiveInformation'; Value = @(@{ groups = @(@{ Name = 'Default'; Operator = 'Or'; labels = @(@{ name = $LabelIds[${q(NO_COPILOT)}]; type = 'Sensitivity' }) }) }) }) } }
    New-DlpCompliancePolicy -Name $policy -Locations $where -EnforcementPlanes @('CopilotExperiences') -Mode Enable
    New-DlpComplianceRule -Name $policy -Policy $policy -AdvancedRule $rule -RestrictAccess @(@{ setting = 'ExcludeContentProcessing'; value = 'Block' })
  }
}
` : ""}${spo ? `if ($PSCmdlet.ShouldProcess($AdminUrl, 'Connect')) {
  Import-Module Microsoft.Online.SharePoint.PowerShell -UseWindowsPowerShell
  Connect-SPOService -Url $AdminUrl
}
` : ""}
$script:connected = ''
function Invoke-Step($Step, [string]$Way) {
  if (-not $PSCmdlet.ShouldProcess($Step.Site, "$Way - $($Step.Text)")) { return }
  if ($script:connected -ne $Step.Site) {
    Connect-PnPOnline -Url $Step.Site -Interactive -ClientId $ClientId
    $script:connected = $Step.Site
  }
  & $Step[$Way]
  Write-Host "$Way - $($Step.Text)"
}
function Undo-Steps($List) {
  for ($i = $List.Count - 1; $i -ge 0; $i--) {
    try { Invoke-Step $List[$i] 'Undo' } catch { Write-Warning "Undo by hand: $($List[$i].Text). $_" }
  }
}

if ($Rollback) { Undo-Steps $steps; return }
$done = @()
foreach ($step in $steps) {
  try { Invoke-Step $step 'Do'; $done += $step }
  catch {
    Write-Warning "Stopped at: $($step.Text). $_"
    if ($step.TwoCalls) { $done += $step } # its first call may have gone through
    Undo-Steps $done
    throw
  }
}
`;
}
