import { clock, span } from "./time";
import type { Plan, Step, Way } from "./types";

/** PowerShell treats typographic single quotes as quotes too, so all of them are doubled. */
const quote = (s: string) => `'${s.replace(/\s+/g, " ").replace(/['\u2018\u2019\u201a\u201b]/g, "$&$&")}'`;
const comment = (s: string) => `# ${s.replace(/\s+/g, " ")}`;

export const validAccount = (a: string) => /^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/.test(a);

const COMMANDS: Record<Exclude<Way["tool"], "manual">, string[]> = {
  entra: [
    "Update-MgUser -UserId $user -AccountEnabled:$false",
    "Revoke-MgUserSignInSession -UserId $user",
  ],
  exchange: [
    "Set-Mailbox -Identity $user -ForwardingSmtpAddress $null -ForwardingAddress $null -DeliverToMailboxAndForward $false",
    "Get-InboxRule -Mailbox $user | Where-Object { $_.ForwardTo -or $_.RedirectTo -or $_.ForwardAsAttachmentTo } | Disable-InboxRule -Confirm:$false",
  ],
  intune: [
    "$devices = Invoke-MgGraphRequest -Method GET -Uri \"https://graph.microsoft.com/v1.0/users/$user/managedDevices\"",
    "# Personal devices are left alone: retire them in Intune, which removes company data only.",
    "foreach ($device in $devices.value | Where-Object { $_.managedDeviceOwnerType -eq 'company' }) {",
    "  Invoke-MgGraphRequest -Method POST -Uri \"https://graph.microsoft.com/v1.0/deviceManagement/managedDevices/$($device.id)/wipe\"",
    "}",
  ],
  google: [
    "gam update user $user suspended on",
    "if ($LASTEXITCODE -ne 0) { throw 'GAM could not suspend the user' }",
    "gam user $user signout",
    "if ($LASTEXITCODE -ne 0) { throw 'GAM could not sign the user out' }",
  ],
};

const GRAPH_SCOPES = {
  entra: ["User.ReadWrite.All", "User.RevokeSessions.All"],
  intune: ["User.Read.All", "DeviceManagementManagedDevices.Read.All", "DeviceManagementManagedDevices.PrivilegedOperations.All"],
};

export function runbook(ways: Way[], plan: Plan, leaves: number, account: string): string {
  const way = (s: Step) => ways.find((w) => w.id === s.wayId)!;
  const byHand = (text: string) => [`Write-Host ${quote(`BY HAND: ${text}`)}`, "Read-Host 'Press Enter when it is done'"];
  const lines = [
    "# Read every line before you run it. Written from a plan, never run against a tenant.",
    "# Needs: Microsoft.Graph, ExchangeOnlineManagement, and GAM for the Google lines.",
    "$ErrorActionPreference = 'Stop'",
    `$user = ${quote(account)}`,
  ];
  const tools = new Set(plan.steps.filter((s) => s.type === "cut").map((s) => way(s).tool));
  const scopes = (["entra", "intune"] as const).flatMap((t) => (tools.has(t) ? GRAPH_SCOPES[t] : []));
  if (scopes.length) lines.push(`Connect-MgGraph -NoWelcome -Scopes ${scopes.map(quote).join(", ")}`);
  if (tools.has("exchange")) lines.push("Connect-ExchangeOnline -ShowBanner:$false");
  lines.push("");
  for (const s of plan.prep) {
    const w = way(s);
    lines.push(comment(`BEFORE LEAVING, start ${clock(leaves, s.start)}: ${w.handover!.what} (${w.handover!.by === "it" ? "IT" : "the leaver"}, ${span(w.handover!.minutes)})`));
  }
  for (const s of plan.steps) {
    const w = way(s);
    lines.push("", comment(`${clock(leaves, s.start)} to ${clock(leaves, s.finish)}: ${w.name}`));
    if (s.type === "handover" || s.handoverFirst) lines.push(...byHand(w.handover!.what));
    if (s.type === "cut") lines.push(...(w.tool === "manual" ? byHand(w.step) : COMMANDS[w.tool]));
  }
  const later = ways.filter((w) => w.later);
  if (later.length) lines.push("", "# NOT YET", ...later.map((w) => comment(`${w.name}: ${w.later}`)));
  return lines.join("\n") + "\n";
}
