import { createHash } from "node:crypto";
import { readCsv, splitCsv } from "./csv.js";
import { readFdx } from "./fdx.js";
import { addDays, isObject, str, writtenDate, type Json } from "./fields.js";
import { joinPending } from "./join.js";
import { readMastercard } from "./mastercard.js";
import { ALL_RULES, NotRecognised, type Entry, type Fate, type Format, type Imported, type Rules } from "./types.js";

/** Part of the rules hash: raise it with every change to what an importer does. */
export const IMPORTER_VERSION = "1";

export const sha256 = (text: string): string => createHash("sha256").update(text).digest("hex");
export const rulesHash = (format: Format, rules: Rules): string =>
  sha256(JSON.stringify([IMPORTER_VERSION, format, rules.direction, rules.join_pending, rules.own_transfers]));

/** The three rules belong to the new supplier's importer. The importer in production and the plain table have nothing to switch. */
export const rulesFor = (format: Format, rules: Rules): Rules => (format === "fdx" ? rules : ALL_RULES);

export function importEntry(entry: Entry, chosen: Rules): Imported {
  const rules = rulesFor(entry.format, chosen);
  const draft = entry.format === "csv" ? readCsv(entry.payload)
    : entry.format === "fdx" ? readFdx(entry.payload, rules) : readMastercard(entry.payload);
  const usable = new Map(draft.accounts.map((a) => [a.id, a]));
  const fates: Fate[] = [];
  const byKey = new Map<string, (typeof draft.rows[number] & { ok: true })>();

  for (const r of draft.rows) {
    if (!r.ok) { fates.push({ ref: r.ref, outcome: r.outcome, reason: r.reason }); continue; }
    const account = usable.get(r.record.account);
    if (!account) { fates.push({ ref: r.ref, outcome: "not_understood", reason: "its account is not in the account list" }); continue; }
    if (account.unusable) { fates.push({ ref: r.ref, outcome: "dropped", reason: `account not used: ${account.unusable}` }); continue; }
    const twin = byKey.get(r.key);
    if (!twin) { byKey.set(r.key, r); continue; }
    if (twin.record.status !== r.record.status) {
      const [keep, drop] = r.record.status === "posted" ? [r, twin] : [twin, r];
      byKey.set(r.key, keep);
      fates.push({ ref: drop.ref, outcome: "joined", reason: `pending copy of record ${keep.ref + 1}, same id` });
    } else fates.push({ ref: r.ref, outcome: "dropped", reason: `repeats the id of record ${twin.ref + 1}` });
  }

  let records = [...byKey.values()].map((r) => r.record).sort((a, b) => a.ref - b.ref);
  if (rules.join_pending) {
    const joined = joinPending(records);
    for (const [pending, posted] of joined) fates.push({ ref: pending, outcome: "joined", reason: `pending copy of record ${posted + 1}, new id` });
    records = records.filter((r) => !joined.has(r.ref));
  }
  for (const r of records) fates.push({ ref: r.ref, outcome: "used", reason: "" });
  fates.sort((a, b) => a.ref - b.ref);
  const counts = { used: 0, joined: 0, dropped: 0, not_understood: 0 };
  for (const f of fates) counts[f.outcome]++;
  return {
    person: entry.person, supplier: entry.format, fetched_at: entry.fetched_at, records, fates, counts,
    accounts: draft.accounts.filter((a) => !a.unusable).map(({ id, kind, name, mask, balance_cents }) => ({ id, kind, name, mask, balance_cents })),
    problems: [...draft.problems, ...draft.accounts.flatMap((a) => (a.unusable ? [`Account not used. ${a.unusable}`] : []))],
  };
}

export const rawRecords = (entry: Entry): unknown[] => (Array.isArray(entry.payload.transactions) ? entry.payload.transactions : []);

const FORMATS: Format[] = ["mastercard-open-finance-us", "fdx", "csv"];

function detect(payload: Json): Format {
  const rows = (Array.isArray(payload.transactions) ? payload.transactions : []).filter(isObject);
  const accounts = (Array.isArray(payload.accounts) ? payload.accounts : []).filter(isObject);
  const wrapped = [...rows, ...accounts].some((x) => Object.keys(x).some((k) => /^[a-z]+(Transaction|Account)$/.test(k) && isObject(x[k])));
  if (wrapped || rows.some((r) => "transactionId" in r || "postedTimestamp" in r)) return "fdx";
  if (rows.some((r) => "postedDate" in r || "transactionDate" in r)) return "mastercard-open-finance-us";
  throw new NotRecognised("The file is neither of the two supplier formats nor a CSV with the documented columns");
}

/** Splits a file into people. Accepts one supplier answer as it is, a list of people, or a CSV. */
export function splitFile(text: string): Entry[] {
  const trimmed = text.trimStart();
  if (!trimmed) throw new NotRecognised("The file is empty");
  if (!/^[{[]/.test(trimmed)) return splitCsv(text);
  let data: unknown;
  try { data = JSON.parse(trimmed); } catch { throw new NotRecognised("The file is not valid JSON"); }
  if (!isObject(data)) throw new NotRecognised("The file must hold one JSON object");
  if (Array.isArray(data.people)) {
    const seen = new Set<string>();
    return data.people.map((p) => {
      if (!isObject(p) || !isObject(p.payload) || !str(p.person)) throw new NotRecognised("Every entry in people needs person and payload");
      const [person, named] = [str(p.person)!, FORMATS.find((f) => f === data.format)];
      if (seen.has(person)) throw new NotRecognised("A person appears twice in people");
      seen.add(person);
      return { person, format: named ?? detect(p.payload), fetched_at: writtenDate(p.fetched_at), payload: p.payload };
    });
  }
  if (!Array.isArray(data.transactions)) throw new NotRecognised("The file has no transactions and no people");
  const format = detect(data);
  if (format === "fdx") return [{ person: "person", format, fetched_at: null, payload: data }];
  // Ids repeat across customers, so a file with several customers is several people.
  const customer = (x: unknown) => (isObject(x) ? str(x.customerId) : null) ?? "person";
  const accounts = Array.isArray(data.accounts) ? data.accounts : null;
  return [...Map.groupBy(data.transactions as unknown[], customer)].map(([person, transactions]) => ({
    person, format, fetched_at: null,
    payload: { ...(accounts ? { accounts: accounts.filter((a) => !isObject(a) || !("customerId" in a) || customer(a) === person) } : {}), transactions },
  }));
}

export interface Pairing { fetched_on: string; notes: string[]; people: { person: string; current: Entry; next: Entry }[] }

const today = () => new Date().toISOString().slice(0, 10);

/** Brings two files together person by person and settles the one day both sides are measured from. */
export function pairFiles(current: Entry[], next: Entry[], fetchedOn?: string): Pairing {
  if (!current.length || !next.length) throw new NotRecognised("A file has no people in it");
  const notes: string[] = [];
  // One person in each file is the same person, whatever the two suppliers call them.
  if (current.length === 1 && next.length === 1) next = [{ ...next[0]!, person: current[0]!.person }];
  const [a, b] = [new Map(current.map((e) => [e.person, e])), new Map(next.map((e) => [e.person, e]))];
  const missing = (n: number, where: string) => { if (n) notes.push(`${n} ${n === 1 ? "person is" : "people are"} missing in ${where}`); };
  missing([...a.keys()].filter((p) => !b.has(p)).length, "the new file");
  missing([...b.keys()].filter((p) => !a.has(p)).length, "the current file");
  const empty = (person: string, like: Entry): Entry => ({ person, format: like.format, fetched_at: null, payload: { accounts: [], transactions: [] } });

  const stated = [...new Set([...current, ...next].map((e) => e.fetched_at).filter((d) => d !== null))].sort();
  let fetched_on = fetchedOn ?? stated[0];
  if (!fetchedOn && stated.length > 1) notes.push(`The files name different fetch dates; ${stated[0]} is used for both`);
  if (!fetched_on) {
    const last = (entries: Entry[]) => entries.flatMap((e) => importEntry(e, ALL_RULES).records.map((r) => r.date)).sort().at(-1);
    const ends = [last(current), last(next)].filter((d) => d !== undefined).sort();
    fetched_on = ends.length ? addDays(ends.at(-1)!, 1) : today();
    notes.push(`No fetch date was given; the day after the last record, ${fetched_on}, is used`);
  }
  return {
    fetched_on, notes,
    people: [...new Set([...a.keys(), ...b.keys()])].map((person) => ({
      person, current: a.get(person) ?? empty(person, current[0]!), next: b.get(person) ?? empty(person, next[0]!),
    })),
  };
}

/** The part of an import that crosses to the calculator. */
export function toSide(entry: Entry, body: string, rules: Rules, definition: { base: string; edit: unknown }) {
  const i = importEntry(entry, rules);
  const applied = rulesFor(entry.format, rules);
  return {
    supplier: i.supplier, accounts: i.accounts, records: i.records, problems: i.problems, counts: i.counts,
    own_transfers: applied.own_transfers, definition, raw_hash: sha256(body), rules_hash: rulesHash(entry.format, applied),
  };
}

