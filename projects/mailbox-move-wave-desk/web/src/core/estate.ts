import { parseCsv, type Table } from "./csv";

export type Right = "FullAccess" | "SendAs" | "SendOnBehalf" | "Calendar";
/** Service: an account that opens most mailboxes. Nobody sits behind it, so it takes no place at the support desk. */
export type Kind = "User" | "Shared" | "Room" | "Service";

export interface Mailbox {
  address: string;
  name: string;
  kind: Kind;
  department: string;
  sizeGB: number;
  largestItemMB: number;
  fileWave: number | null;
}
/** One person who can work in one mailbox, with every right that lets them. */
export interface Link {
  person: string;
  mailbox: string;
  rights: Right[];
  via: string[];
  /** Days used in the 90-day audit window. Null when not known: no audit file, or calendar access without a row. */
  days: number | null;
}
/** A grant as it stands in the source, before groups are expanded. The scripts replay these. */
export interface Grant {
  mailbox: string;
  trustee: string;
  right: Right;
  level: string;
}
export interface Dropped {
  reason: string;
  count: number;
  examples: string[];
}
export interface Estate {
  mailboxes: Mailbox[];
  links: Link[];
  grants: Grant[];
  groups: { name: string; members: string[]; groups: string[] }[];
  /** Deny entries, which a group grant in the target would otherwise undo. */
  denies: { mailbox: string; trustee: string; right: Right }[];
  /** Service accounts that open most mailboxes. */
  wide: string[];
  dropped: Dropped[];
  hasUsage: boolean;
}
export type FileKind = "mailboxes" | "permissions" | "members" | "usage";

const MAX_MAILBOXES = 3000;

export function detect(table: Table): FileKind | null {
  const has = (...n: string[]) => n.some((x) => table.headers.includes(x));
  if (has("daysused")) return "usage";
  if (has("group") && has("member")) return "members";
  if (has("accessrights")) return "permissions";
  if (has("address", "primarysmtpaddress") && has("type", "recipienttypedetails")) return "mailboxes";
  return null;
}

const KINDS: Record<string, Kind> = {
  user: "User", usermailbox: "User", linkedmailbox: "User", remoteusermailbox: "User",
  shared: "Shared", sharedmailbox: "Shared",
  room: "Room", roommailbox: "Room", equipmentmailbox: "Room", equipment: "Room",
};
const CALENDAR_WRITE = /^(owner|editor|publishingeditor|author|publishingauthor)$/i;

export class ImportError extends Error {
  constructor(public problems: string[]) {
    super(problems.join("\n"));
  }
}

export function buildEstate(files: Partial<Record<FileKind, string>>): Estate {
  const problems: string[] = [];
  const read = (kind: FileKind) => {
    const text = files[kind];
    if (text === undefined) return null;
    try {
      return parseCsv(text);
    } catch (e) {
      problems.push(`${kind}: ${(e as Error).message}`);
      return null;
    }
  };
  const boxTable = read("mailboxes"), permTable = read("permissions"), memberTable = read("members"), usageTable = read("usage");
  if (files.mailboxes === undefined) problems.push("The mailbox list is missing (columns Address and Type).");
  if (files.permissions === undefined) problems.push("The permission list is missing (columns Mailbox, Trustee and AccessRights).");

  const mailboxes: Mailbox[] = [];
  const byAddress = new Map<string, Mailbox>();
  for (const r of boxTable?.rows ?? []) {
    const address = r.get("Address", "PrimarySmtpAddress").toLowerCase();
    const type = r.get("Type", "RecipientTypeDetails");
    const kind = KINDS[type.toLowerCase()];
    const num = (label: string, raw: string) => {
      const v = raw === "" ? 0 : Number(raw);
      if (!Number.isFinite(v) || v < 0) problems.push(`mailboxes line ${r.line}: ${label} "${raw}" is not a number.`);
      return v;
    };
    if (!/^[^@\s]+@[^@\s]+$/.test(address)) problems.push(`mailboxes line ${r.line}: "${address}" is not an address.`);
    else if (byAddress.has(address)) problems.push(`mailboxes line ${r.line}: ${address} is listed twice.`);
    if (!kind) problems.push(`mailboxes line ${r.line}: type "${type}" is not a user, shared or room mailbox.`);
    const waveText = r.get("Wave");
    const wave = waveText === "" ? null : Number(waveText);
    if (wave !== null && (!Number.isInteger(wave) || wave < 1 || wave > 52)) problems.push(`mailboxes line ${r.line}: wave "${waveText}" must be a whole number from 1 to 52.`);
    const m: Mailbox = {
      address, kind, name: r.get("DisplayName", "Name") || address, department: r.get("Department") || "No department",
      sizeGB: num("size", r.get("SizeGB")), largestItemMB: num("largest item", r.get("LargestItemMB")), fileWave: wave,
    };
    byAddress.set(address, m);
    mailboxes.push(m);
  }
  if (boxTable && !mailboxes.length) problems.push("The mailbox list has no rows.");
  if (mailboxes.length > MAX_MAILBOXES) problems.push(`The list has ${mailboxes.length} mailboxes. This page plans up to ${MAX_MAILBOXES}.`);
  if (problems.length) throw new ImportError(problems.slice(0, 12));

  const groupMap = new Map<string, string[]>();
  for (const r of memberTable?.rows ?? []) {
    const g = r.get("Group").toLowerCase(), m = r.get("Member").toLowerCase();
    if (g && m) groupMap.set(g, [...(groupMap.get(g) ?? []), m]);
  }
  const expand = (g: string) => {
    const people = new Set<string>(), seen = new Set<string>(), todo = [g];
    while (todo.length) {
      const next = todo.pop()!;
      if (seen.has(next)) continue;
      seen.add(next);
      for (const m of groupMap.get(next) ?? []) groupMap.has(m) ? todo.push(m) : people.add(m);
    }
    return [...people];
  };

  const dropped = new Map<string, Dropped>();
  const drop = (reason: string, example: string) => {
    const d = dropped.get(reason) ?? { reason, count: 0, examples: [] };
    d.count++;
    if (d.examples.length < 3 && !d.examples.includes(example)) d.examples.push(example);
    dropped.set(reason, d);
  };

  const grants: Grant[] = [];
  const denied = new Set<string>();
  const denies: Estate["denies"] = [];
  const yes = (s: string) => /^(true|1|yes)$/i.test(s);
  for (const r of permTable?.rows ?? []) {
    const mailbox = r.get("Mailbox", "Identity").toLowerCase();
    const trustee = r.get("Trustee", "User").toLowerCase();
    if (!byAddress.has(mailbox)) { drop("The mailbox is not in the mailbox list", mailbox || `line ${r.line}`); continue; }
    if (trustee === "nt authority\\self" || trustee === mailbox) { drop("The owner's own access", mailbox); continue; }
    if (/^s-1-5-/.test(trustee)) { drop("The account behind it was deleted (only a SID is left)", mailbox); continue; }
    if (yes(r.get("IsInherited"))) { drop("Inherited from the server or database, so it does not move", trustee); continue; }
    if (!byAddress.has(trustee) && !groupMap.has(trustee)) { drop("The person or group has no mailbox and no member list here", trustee || `line ${r.line}`); continue; }
    for (const raw of r.get("AccessRights").replace(/[{}]/g, "").split(/[,;]/).map((s) => s.trim()).filter(Boolean)) {
      const [name, folderLevel] = raw.split(":");
      let right: Right;
      let level = "";
      if (/^full\s?access$/i.test(name)) right = "FullAccess";
      else if (/^send\s?as$/i.test(name)) right = "SendAs";
      else if (/^sendonbehalf$/i.test(name)) right = "SendOnBehalf";
      else if (/^calendar$/i.test(name)) {
        if (!CALENDAR_WRITE.test(folderLevel ?? "")) { drop("Read-only calendar sharing", trustee); continue; }
        right = "Calendar";
        level = folderLevel;
      } else if (/^readpermission$/i.test(name)) continue;
      else { drop(`Right not planned for: ${name}`, trustee); continue; }
      if (yes(r.get("Deny"))) {
        for (const p of groupMap.has(trustee) ? expand(trustee) : [trustee]) denied.add(`${mailbox}|${p}|${right}`);
        denies.push({ mailbox, trustee, right });
        drop("A deny entry: it cancels the matching grant", `${trustee} on ${mailbox}`);
      } else grants.push({ mailbox, trustee, right, level });
    }
  }

  // Backup, journal and search accounts open everything. Grouping by them would put the whole estate in one wave.
  const reach = new Map<string, Set<string>>();
  for (const g of grants) if (g.right === "FullAccess") reach.set(g.trustee, (reach.get(g.trustee) ?? new Set()).add(g.mailbox));
  const wide = new Set([...reach].filter(([, s]) => s.size >= 10 && s.size >= mailboxes.length * 0.3).map(([t]) => t));

  for (const m of mailboxes) if (wide.has(m.address) && m.kind === "User") m.kind = "Service";

  const usage = new Map<string, number>();
  const usageProblems: string[] = [];
  for (const r of usageTable?.rows ?? []) {
    const days = Number(r.get("DaysUsed"));
    if (r.get("DaysUsed") === "" || !Number.isFinite(days) || days < 0 || days > 90) usageProblems.push(`usage line ${r.line}: days used "${r.get("DaysUsed")}" must be from 0 to 90.`);
    usage.set(`${r.get("Mailbox").toLowerCase()}|${r.get("Delegate").toLowerCase()}`, days);
  }
  if (usageProblems.length) throw new ImportError(usageProblems.slice(0, 12));

  const links = new Map<string, Link>();
  for (const g of grants) {
    if (wide.has(g.trustee)) { drop("Opens a third or more of all mailboxes: a service account, set up in the target before weekend 1", g.trustee); continue; }
    const isGroup = groupMap.has(g.trustee);
    for (const person of isGroup ? expand(g.trustee) : [g.trustee]) {
      if (person === g.mailbox) continue;
      if (!byAddress.has(person)) { drop("A group member without a mailbox here", person); continue; }
      if (denied.has(`${g.mailbox}|${person}|${g.right}`)) continue;
      const key = `${person}|${g.mailbox}`;
      const link: Link = links.get(key) ?? {
        person, mailbox: g.mailbox, rights: [], via: [],
        days: usageTable ? (usage.get(`${g.mailbox}|${person}`) ?? 0) : null,
      };
      if (!link.rights.includes(g.right)) link.rights.push(g.right);
      if (isGroup && !link.via.includes(g.trustee)) link.via.push(g.trustee);
      links.set(key, link);
    }
  }

  // The mail audit does not record work in a calendar, so a missing row proves nothing there.
  for (const l of links.values()) if (l.days === 0 && l.rights.every((r) => r === "Calendar") && !usage.has(`${l.mailbox}|${l.person}`)) l.days = null;

  return {
    mailboxes,
    links: [...links.values()],
    denies,
    wide: [...wide],
    grants: grants.filter((g) => !wide.has(g.trustee)).filter((g) => groupMap.has(g.trustee) || !denied.has(`${g.mailbox}|${g.trustee}|${g.right}`)),
    groups: [...groupMap].map(([name, m]) => ({ name, members: m.filter((x) => !groupMap.has(x)), groups: m.filter((x) => groupMap.has(x)) })),
    dropped: [...dropped.values()].sort((a, b) => b.count - a.count),
    hasUsage: !!usageTable,
  };
}
