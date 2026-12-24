import { analyse, readySteps, type Desk, type Path, type Step } from "./desk";
import { show } from "./dates";

const flat = (s: string) => s.replace(/[\p{Cc}\u2028\u2029]+/gu, " ");
/** PowerShell also ends a single-quoted string at a curly quote, so every kind is doubled. */
export const quote = (s: string) => `'${flat(s).replace(/['\u2018-\u201b]/g, "$&$&")}'`;

function lines(step: Step, paths: Path[]): string[] | null {
  const each = (f: (p: Path) => string[]) => paths.flatMap(f);
  switch (`${step.act}:${step.system}`) {
    case "disable:entra": return each((p) => [`Update-MgUser -UserId ${quote(p.row!["id"])} -AccountEnabled:$false`, `Revoke-MgUserSignInSession -UserId ${quote(p.row!["id"])}`]);
    case "forward:forwards": return each((p) => [`Invoke-Gam user ${quote(p.key)} forward off`]);
    case "revoke:grants": return each((p) => [`Invoke-Gam user ${quote(p.row!["user"])} delete token clientid ${quote(p.row!["clientid"])}`]);
    case "disable:google": return each((p) => [`Invoke-Gam user ${quote(p.key)} signout`, `Invoke-Gam update user ${quote(p.key)} suspended on`]);
    case "disable:slack": return each((p) => [`Invoke-RestMethod -Method Delete -Uri ('https://api.slack.com/scim/v2/Users/' + [uri]::EscapeDataString(${quote(p.row!["userid"])})) -Headers @{ Authorization = "Bearer $env:SLACK_SCIM_TOKEN" }`]);
    case "wipe:devices": return each((p) => [`Clear-MgDeviceManagementManagedDevice -ManagedDeviceId ${quote(p.row!["device id"])}`]);
    case "retire:devices": return each((p) => [`Invoke-MgRetireDeviceManagementManagedDevice -ManagedDeviceId ${quote(p.row!["device id"])}`]);
    default: return null;
  }
}

export function script(d: Desk, person: string): string {
  const l = analyse(d).leavers.find((x) => x.person.id === person);
  if (!l) return "";
  const ready = new Set(readySteps(l).map((s) => s.id));
  const body = l.steps.flatMap((s) => {
    const cmds = ready.has(s.id) ? lines(s, l.paths.filter((p) => s.paths.includes(p.id))) : null;
    if (cmds) return [`Invoke-Step ${quote(s.title)} {`, ...cmds.map((c) => `  ${c}`), "}", ""];
    const why = s.status === "sent" ? "already sent" : s.status === "later" ? "not before the last day ends" : s.status === "needs-person" || s.status === "waits" ? "needs a decision on the desk first" : "by hand";
    return [`# NOT INCLUDED (${why}): ${flat(s.title)}`, ""];
  });
  return [
    `# ${flat(l.person.name)}, prepared ${show(d.asOf)}. Read it before you run it.`,
    "# Needs Microsoft.Graph and GAM, signed in as an administrator:",
    "# Connect-MgGraph -Scopes 'User.ReadWrite.All','DeviceManagementManagedDevices.PrivilegedOperations.All'",
    "",
    "$script:failed = @()",
    "function Invoke-Gam { & gam @args; if ($LASTEXITCODE -ne 0) { throw \"gam ended with $LASTEXITCODE\" } }",
    "# One failed step must not keep the others from running.",
    "function Invoke-Step([string]$Title, [scriptblock]$Do) {",
    "  $ErrorActionPreference = 'Stop'",
    "  try { & $Do | Out-Null; Write-Host \"sent    $Title\" } catch { $script:failed += $Title; Write-Warning \"FAILED  $Title : $_\" }",
    "}", "", ...body,
    "if ($script:failed.Count) { Write-Warning \"$($script:failed.Count) step(s) failed. Run them again before you take new exports.\"; exit 1 }", "",
  ].join("\n");
}
