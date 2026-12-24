import { toCsv } from "./csv";
import type { Estate, Grant } from "./estate";
import { ITEM_LIMIT_MB, PATHS, review, type Config, type Path, type Split, type Waves } from "./rules";

export interface Target {
  /** Routing domain of the target tenant. */
  domain: string;
  firstFriday: string;
}

export function weekendDate(firstFriday: string, weekend: number, plusDays = 0): string {
  const d = new Date(`${firstFriday}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + (weekend - 1) * 7 + plusDays);
  return d.toISOString().slice(0, 10);
}
export const mondayDate = (firstFriday: string, weekend: number) => weekendDate(firstFriday, weekend, 3);

export function target(address: string, path: Path, domain: string): string {
  return path === "hybrid" ? address : `${address.split("@")[0]}@${domain}`;
}

/** The production domain stays in the source until the last weekend, so two old domains can collide on one new address. */
export function addressProblems(estate: Estate, path: Path, domain: string): string[] {
  const seen = new Map<string, string[]>();
  for (const a of [...estate.mailboxes.map((m) => m.address), ...estate.groups.map((g) => g.name)]) {
    const t = target(a, path, domain);
    seen.set(t, [...(seen.get(t) ?? []), a]);
  }
  return [...seen].filter(([, s]) => s.length > 1).map(([t, s]) => `${s.join(" and ")} would both become ${t}. Rename one first.`);
}

/** PowerShell ends a single-quoted string at a curly quote too, so all of them are doubled. */
export function quote(s: string): string {
  return `'${s.replace(/[\r\n]+/g, " ").replace(/['\u2018\u2019\u201A\u201B]/g, (c) => c + c)}'`;
}

export function movesFile(estate: Estate, cfg: Config, waves: Waves, weekend: number, t: Target): string {
  const here = estate.mailboxes.filter((m) => waves[m.address] === weekend);
  if (cfg.path === "hybrid") return toCsv(["EmailAddress"], here.map((m) => [m.address]));
  return toCsv(
    ["SourceAddress", "TargetAddress", "Type", "SizeGB", "LargestItemMB", "Check"],
    here.map((m) => [m.address, target(m.address, cfg.path, t.domain), m.kind === "Service" ? "User" : m.kind, m.sizeGB, m.largestItemMB, m.largestItemMB > ITEM_LIMIT_MB ? `Remove the item over ${ITEM_LIMIT_MB} MB first` : ""]),
  );
}

export const whatStops = (s: Split, path: Path) =>
  s.link.rights.filter((r) => PATHS[path].rights[r].effect !== "works").map((r) => PATHS[path].rights[r].text).join("; ");

export function mondayFile(estate: Estate, cfg: Config, waves: Waves, weekend: number, t: Target): string {
  const name = new Map(estate.mailboxes.map((m) => [m.address, m.name]));
  const rows = (review(estate, cfg, waves).weekends[weekend - 1]?.monday ?? []).filter((s) => whatStops(s, cfg.path));
  return toCsv(
    ["Person", "Address", "Mailbox", "What they will notice", "Back to normal", "Days used in last 90"],
    rows.map((s) => [name.get(s.link.person)!, s.link.person, name.get(s.link.mailbox)!, whatStops(s, cfg.path), mondayDate(t.firstFriday, s.until), s.link.days ?? "not known"]),
  );
}

const HEADER = (title: string, cmdlet: string, connect: string) => `# ${title}
# Run with -WhatIf first. It is safe to run twice.
[CmdletBinding(SupportsShouldProcess)]
param()

if (-not (Get-Command ${cmdlet} -ErrorAction SilentlyContinue)) {
    throw 'Connect first: ${connect}'
}
$script:ok = 0
$script:failed = 0
function Step([string]$What, [scriptblock]$Do) {
    if (-not $PSCmdlet.ShouldProcess($What)) { return }
    try {
        & $Do | Out-Null
        $script:ok++
    }
    catch {
        if ($_.Exception.Message -match 'already a member|already exists|existing permission') { $script:ok++; return }
        $script:failed++
        Write-Output "FAILED $What : $($_.Exception.Message)"
    }
}
$ErrorActionPreference = 'Stop'
`;
const FOOTER = `
Write-Output "$script:ok done, $script:failed failed"
`;
const CONNECT = "Connect-ExchangeOnline (GCC High: add -ExchangeEnvironmentName O365USGovGCCHigh)";

/** Replays in the target the grants that become whole on this weekend. */
export function rightsScript(estate: Estate, cfg: Config, waves: Waves, weekend: number, t: Target): string {
  const at = (a: string) => quote(target(a, cfg.path, t.domain));
  const step = (what: string, does: string) => `Step ${quote(what)} { ${does} }`;
  const groups = new Map(estate.groups.map((g) => [g.name, g]));
  const lines: string[] = [];
  const date = weekendDate(t.firstFriday, weekend);

  const members = (g: string, seen = new Set<string>()): string[] => {
    if (seen.has(g)) return [];
    seen.add(g);
    const it = groups.get(g)!;
    return [...it.members, ...it.groups.flatMap((x) => members(x, seen))];
  };

  if (cfg.path === "hybrid") {
    // Directory sync does not carry Send As, so the cloud side needs its own entry from the first split on.
    for (const g of estate.grants.filter((x) => x.right === "SendAs")) {
      const ends = [g.mailbox, ...(groups.has(g.trustee) ? members(g.trustee) : [g.trustee])].map((a) => waves[a]).filter(Boolean);
      if (Math.min(...ends) === weekend) lines.push(step(`${g.trustee} send as ${g.mailbox}`, `Add-RecipientPermission -Identity ${at(g.mailbox)} -Trustee ${at(g.trustee)} -AccessRights SendAs -Confirm:$false`));
    }
    return `${HEADER(`Weekend ${weekend}, ${date}: Send As in the cloud. Leave the on-premises entries in place.`, "Add-RecipientPermission", CONNECT)}\n${lines.join("\n") || "# Nothing to add this weekend."}\n${FOOTER}`;
  }

  const used = new Set<string>();
  const use = (g: string) => {
    if (used.has(g)) return;
    used.add(g);
    groups.get(g)!.groups.forEach(use);
  };
  estate.grants.forEach((g) => groups.has(g.trustee) && use(g.trustee));
  if (weekend === 1 && used.size) {
    lines.push("# Groups that carry access");
    for (const g of used) lines.push(step(`create ${g}`, `if (-not (Get-DistributionGroup -Identity ${at(g)} -ErrorAction SilentlyContinue)) { New-DistributionGroup -Name ${quote(g.split("@")[0])} -PrimarySmtpAddress ${at(g)} -Type Security }`));
    for (const g of used) for (const inner of groups.get(g)!.groups) lines.push(step(`${inner} into ${g}`, `Add-DistributionGroupMember -Identity ${at(g)} -Member ${at(inner)}`));
  }
  const joins = [...used].flatMap((g) => groups.get(g)!.members.filter((m) => waves[m] === weekend).map((m) => step(`${m} into ${g}`, `Add-DistributionGroupMember -Identity ${at(g)} -Member ${at(m)}`)));
  if (joins.length) lines.push("# People who arrive this weekend", ...joins);

  const command = (g: Grant) => ({
    FullAccess: `Add-MailboxPermission -Identity ${at(g.mailbox)} -User ${at(g.trustee)} -AccessRights FullAccess -InheritanceType All`,
    SendAs: `Add-RecipientPermission -Identity ${at(g.mailbox)} -Trustee ${at(g.trustee)} -AccessRights SendAs -Confirm:$false`,
    SendOnBehalf: `Set-Mailbox -Identity ${at(g.mailbox)} -GrantSendOnBehalfTo @{Add=${at(g.trustee)}}`,
    Calendar: `Add-MailboxFolderPermission -Identity ${quote(`${target(g.mailbox, cfg.path, t.domain)}:\\Calendar`)} -User ${at(g.trustee)} -AccessRights ${/^\w+$/.test(g.level) ? g.level : "Editor"}`,
  })[g.right];
  const ready = (mailbox: string, trustee: string) => Math.max(waves[mailbox], groups.has(trustee) ? 1 : waves[trustee]) === weekend;
  const grants = estate.grants.filter((g) => ready(g.mailbox, g.trustee)).map((g) => step(`${g.trustee} ${g.right} on ${g.mailbox}`, command(g)));
  if (grants.length) lines.push("# Access whose two ends are now both here", ...grants);
  for (const d of estate.denies.filter((x) => ready(x.mailbox, x.trustee))) {
    lines.push(
      d.right === "FullAccess"
        ? step(`deny ${d.trustee} on ${d.mailbox}`, `Add-MailboxPermission -Identity ${at(d.mailbox)} -User ${at(d.trustee)} -AccessRights FullAccess -Deny`)
        : `# By hand: ${d.trustee.replace(/[\r\n]/g, " ")} was denied ${d.right} on ${d.mailbox} in the source.`,
    );
  }
  if (weekend === 1 && estate.wide.length) lines.push(`# Not included, set these service accounts up yourself: ${estate.wide.join(", ")}`);
  return `${HEADER(`Weekend ${weekend}, ${date}: access that can work again in the target`, "Add-MailboxPermission", CONNECT)}\n${lines.join("\n") || "# Nothing to grant this weekend."}\n${FOOTER}`;
}

/** Hybrid only: starts the sync now and completes on the Friday evening. */
export function batchScript(cfg: Config, weekend: number, t: Target): string {
  const date = weekendDate(t.firstFriday, weekend);
  return `# Weekend ${weekend}: syncs now, switches over on ${date} at 20:00 local time.
# Fill in the name shown by Get-MigrationEndpoint.
param([Parameter(Mandatory)][string]$Endpoint)

if (-not (Get-Command New-MigrationBatch -ErrorAction SilentlyContinue)) {
    throw 'Connect first: ${CONNECT}'
}
$file = Join-Path $PSScriptRoot 'weekend-${weekend}-moves.csv'
$batch = @{
    Name                 = 'weekend-${weekend}-${cfg.next > 1 ? "replanned-" : ""}${date}'
    SourceEndpoint       = $Endpoint
    TargetDeliveryDomain = ${quote(t.domain)}
    CSVData              = [IO.File]::ReadAllBytes($file)
    AutoStart            = $true
    CompleteAfter        = ([datetime]'${date}T20:00:00').ToUniversalTime()
}
New-MigrationBatch @batch
`;
}
