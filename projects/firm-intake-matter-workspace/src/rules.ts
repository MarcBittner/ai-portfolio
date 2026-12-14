import type { Db } from "./db";
import { Conflict, Deadline, Extracted, MATTER_TYPES, MatterType } from "./types";

const PERIODS: Record<MatterType, { years: number; basis: string }> = {
  "Personal injury": { years: 2, basis: "two years from the incident (demo table)" },
  Employment: { years: 1, basis: "one year from the incident (demo table)" },
  "Contract dispute": { years: 4, basis: "four years from the breach (demo table)" },
  "Landlord-tenant": { years: 1, basis: "one year from the incident (demo table)" },
  "Intellectual property": { years: 3, basis: "three years from discovery (demo table)" },
};

const KEYWORDS: [MatterType, RegExp][] = [
  ["Personal injury", /\b(injur|accident|collision|slipped|fell)\w*/i],
  ["Employment", /\b(fired|terminated|wrongful|unpaid wages|retaliat)\w*/i],
  ["Landlord-tenant", /\b(evict|landlord|lease|tenant|security deposit)\w*/i],
  ["Intellectual property", /\b(trademark|copyright|patent|logo)\b/i],
  ["Contract dispute", /\b(contract|breach|invoice|supplier|agreement)\w*/i],
];

const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const ENTITY = "[A-Z][\\w&'-]*(?: [A-Z][\\w&'-]*){0,4}\\.?";

export function isoDate(text: string): string | null {
  const iso = /\b(20\d\d)-(\d\d)-(\d\d)\b/.exec(text);
  if (iso) return iso[0];
  const long = new RegExp(`\\b(${MONTHS.join("|")})\\s+(\\d{1,2}),?\\s+(20\\d\\d)\\b`, "i").exec(text);
  if (!long) return null;
  const mm = String(MONTHS.indexOf(long[1].toLowerCase()) + 1).padStart(2, "0");
  return `${long[3]}-${mm}-${long[2].padStart(2, "0")}`;
}

export function extractByRules(text: string): Extracted {
  const clip = (s: string | undefined) => (s ? s.trim().replace(/[.,;]+$/, "").slice(0, 80) : null);
  const client = clip(new RegExp(`(?:[Mm]y name is|I am|I'm|This is|From:)\\s+(${ENTITY})`).exec(text)?.[1]);
  const adverse = clip(new RegExp(`(?:[Aa]gainst|suing|sue|sued by|[Mm]y landlord,?|[Mm]y employer,?)\\s+(${ENTITY})`).exec(text)?.[1]);
  const matterType = KEYWORDS.find(([, re]) => re.test(text))?.[0] ?? null;
  const first = text.replace(/\s+/g, " ").trim().split(/(?<=[.!?])\s/)[0] ?? "";
  return { client, adverse, matterType, incidentDate: isoDate(text), summary: first.slice(0, 160) };
}

export function mergeModel(base: Extracted, raw: string): Extracted {
  const m = /\{[\s\S]*\}/.exec(raw);
  if (!m) throw new Error("the model reply had no JSON");
  let o: Record<string, unknown>;
  try {
    o = JSON.parse(m[0]);
  } catch {
    throw new Error("the model reply was not valid JSON");
  }
  const str = (k: string) => (typeof o[k] === "string" && (o[k] as string).trim() && (o[k] as string).toLowerCase() !== "null" ? (o[k] as string).trim().slice(0, 80) : null);
  const type = MATTER_TYPES.find((t) => t === o.matterType) ?? null;
  const date = typeof o.incidentDate === "string" ? isoDate(o.incidentDate) : null;
  return {
    client: str("client") ?? base.client,
    adverse: str("adverse") ?? base.adverse,
    matterType: type ?? base.matterType,
    incidentDate: date ?? base.incidentDate,
    summary: base.summary,
  };
}

export function deadlineFor(type: MatterType | null, incident: string | null, now = new Date()): Deadline {
  if (!type || !incident) return null;
  const p = PERIODS[type];
  const d = new Date(`${incident}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return null;
  d.setUTCFullYear(d.getUTCFullYear() + p.years);
  return { basis: p.basis, years: p.years, date: d.toISOString().slice(0, 10), daysLeft: Math.round((d.getTime() - now.getTime()) / 86_400_000) };
}

const SUFFIX = /\b(llc|inc|incorporated|corp|corporation|co|company|llp|ltd|group)\b/g;
export function norm(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(SUFFIX, " ").replace(/\s+/g, " ").trim();
}

export function conflictCheck(db: Db, tenantId: string, client: string | null, adverse: string | null): Conflict[] {
  const out: Conflict[] = [];
  const clients = db.prepare("SELECT c.name AS name, m.id AS matter FROM clients c JOIN matters m ON m.client_id = c.id AND m.tenant_id = c.tenant_id WHERE c.tenant_id = ?").all(tenantId);
  const adverses = db.prepare("SELECT adverse AS name, id AS matter FROM matters WHERE tenant_id = ?").all(tenantId);
  if (adverse) for (const r of clients) if (norm(r.name) === norm(adverse)) out.push({ kind: "adverse-to-existing-client", party: r.name, matterId: r.matter, hard: true });
  if (client) for (const r of adverses) if (norm(r.name) === norm(client)) out.push({ kind: "client-is-existing-adverse-party", party: r.name, matterId: r.matter, hard: true });
  return out;
}

export function engagementDraft(x: Extracted, deadline: Deadline, conflicts: Conflict[], firm: string): string {
  const lines = [
    `${firm}: engagement letter, DRAFT for partner review (not sent)`,
    `Client: ${x.client ?? "[client name needed]"}`,
    `Matter: ${x.matterType ?? "[matter type needed]"} against ${x.adverse ?? "[adverse party needed]"}`,
    deadline ? `Time limit to file: ${deadline.date} (${deadline.basis}). ${deadline.daysLeft < 0 ? "This date appears to have passed." : `${deadline.daysLeft} days remain.`}` : "Time limit to file: not computed, incident date or matter type missing.",
    conflicts.length ? `Conflict check: ${conflicts.length} hit(s), partner decision and written reason required before this letter can be issued.` : "Conflict check: no hit among this firm's clients and adverse parties.",
    "Scope, fee terms and signature block are inserted from the firm's template on approval.",
  ];
  return lines.join("\n");
}
