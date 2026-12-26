import type { Book, Break, Cause, Entry, RuleName, Rules, Summary } from "./types";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const monthName = (period: string): string => `${MONTHS[Number(period.slice(5, 7)) - 1]} ${period.slice(0, 4)}`;
export const day = (iso: string): string => `${Number(iso.slice(8))} ${MONTHS[Number(iso.slice(5, 7)) - 1].slice(0, 3)}`;
export const money = (cents: number): string => `${cents < 0 ? "-" : ""}$${(Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
export const plural = (n: number, one: string, many = `${one}s`): string => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export const CAUSE: Record<Cause, { name: string; rule: RuleName | null }> = {
  trip_twice: { name: "One trip, posted by the card tool and the travel tool", rule: "double" },
  run_twice: { name: "A nightly run was sent twice", rule: "key" },
  missing: { name: "Real purchase, not in the ledger", rule: "double" },
  team: { name: "Charged to the wrong team", rule: "team" },
  unmapped: { name: "Stuck in Suspense, no account for the merchant", rule: "merchants" },
  cancelled: { name: "Cancelled trip still in the ledger", rule: "cancelled" },
  later_trip: { name: "Next month's trip expensed now", rule: "later_trips" },
  equipment: { name: "Equipment and small purchases mixed up", rule: "equipment" },
  account: { name: "Wrong or closed account", rule: "merchants" },
  period: { name: "Posted in the wrong month", rule: null },
  amount: { name: "Amount differs from the source", rule: null },
};
export const ORDER = Object.keys(CAUSE) as Cause[];

export const RULE: Record<Exclude<RuleName, "merchants">, { question: string; choices: Record<string, string> }> = {
  double: { question: "When the card tool and the travel tool both send a purchase", choices: {
    none: "Post both", travel_merchants: "Skip every airline, hotel and car charge from the card tool", matched: "Skip a card charge only when a booking has the same person, kind and amount within 5 days" } },
  team: { question: "Which team pays", choices: { tool: "The team stored in the card or travel tool", hr_today: "The person's team in the HR system today", hr_on_date: "The person's team in the HR system on the day of the purchase" } },
  key: { question: "When a run is sent again", choices: { none: "Post its lines again", source: "Send the source id with each line, and refuse an id that is already there" } },
  cancelled: { question: "When a booking is cancelled", choices: { ignore: "Leave the first posting", reverse: "Take the posting out" } },
  later_trips: { question: "When the trip is in a later month", choices: { expense: "Expense it when it is booked", prepaid: "Hold it in Prepaid travel" } },
  equipment: { question: "When a hardware charge is large", choices: { merchant: "Use the merchant's account, whatever the amount", limit: "Post it to Equipment from the limit up" } },
};

export const ruleOf = (cause: Cause): RuleName | null => CAUSE[cause].rule;
export const changed = (a: Rules, b: Rules): RuleName[] => (["double", "key", "team", "cancelled", "later_trips", "equipment"] as RuleName[]).filter((r) => a[r] !== b[r]).concat(JSON.stringify(sorted(a.merchants)) !== JSON.stringify(sorted(b.merchants)) ? ["merchants"] : []);
const lower = (s: string): string => s[0].toLowerCase() + s.slice(1);
const sorted = (m: Record<string, string>) => Object.entries(m).sort(([x], [y]) => x.localeCompare(y));

export interface Row { cause: Cause; now: Break[]; then: Break[]; fresh: number }
export function table(s: Summary): Row[] {
  const seen = new Set(s.now.breaks.map((b) => `${b.cause} ${b.ref}`));
  return ORDER.map((cause) => ({ cause, now: s.now.breaks.filter((b) => b.cause === cause), then: s.trial.breaks.filter((b) => b.cause === cause), fresh: s.trial.breaks.filter((b) => b.cause === cause && !seen.has(`${b.cause} ${b.ref}`)).length }))
    .filter((r) => r.now.length || r.then.length);
}
export const total = (list: Break[]): number => list.reduce((sum, b) => sum + Math.abs(b.amount), 0);

/** Where a purchase was seen, in the words of the exports. */
export function seen(b: Book, ref: string): { where: string; what: string; person: string; date: string; amount: number; team: string } {
  const c = b.cards.find((x) => x.id === ref);
  if (c) return { where: "Card tool", what: `${c.merchant}, ${c.kind}`, person: c.person, date: c.date, amount: c.amount, team: c.team };
  const t = b.bookings.find((x) => x.id === ref)!;
  return { where: "Travel tool", what: `${t.supplier}, ${t.kind}, travels ${day(t.travel)}${t.cancelled ? ", cancelled" : ""}`, person: t.person, date: t.date, amount: t.amount, team: t.team };
}

export function why(b: Book, x: Break): string {
  switch (x.cause) {
    case "trip_twice": return `Both tools posted it. ${money(x.amount)} too much.`;
    case "run_twice": return `The same line is there more than once. ${money(x.amount)} too much.`;
    case "missing": return `No ledger line stands for it. ${money(Math.abs(x.amount))} is missing.`;
    case "team": return `The line is on ${x.now?.join(", ")}. On that day the person was in ${x.right}.`;
    case "unmapped": return "The sync has no account for this merchant.";
    case "cancelled": return `${money(x.amount)} is still there for a trip that did not happen.`;
    case "later_trip": return `The trip is after ${monthName(x.period)}, so it is prepaid, not spend.`;
    case "equipment": return `It stands on ${x.now?.join(", ")}. From ${money(b.equipment_limit)} up it belongs on 1500 Equipment, below that it does not.`;
    case "account": return `It stands on ${x.now?.join(", ")}, which is closed or wrong for it.`;
    case "period": return `It stands in ${x.now?.map(monthName).join(", ")}. It belongs in ${monthName(x.right!)}.`;
    case "amount": return `The ledger is ${money(Math.abs(x.amount))} ${x.amount > 0 ? "above" : "below"} the source. No rule here explains it.`;
  }
}

const safe = (v: string | number): string => { const s = String(v); const t = typeof v === "string" && /^[=+\-@\t\r]/.test(s) ? `'${s}` : s; return /[",\n]/.test(t) ? `"${t.replaceAll('"', '""')}"` : t; };
export const entriesCsv = (entries: Entry[]): string =>
  ["external id,period,account,team,debit,credit,source,memo", ...entries.flatMap((e) => e.lines.map((l) =>
    [e.key, e.period, l.account, l.team, l.amount > 0 ? (l.amount / 100).toFixed(2) : "", l.amount < 0 ? (-l.amount / 100).toFixed(2) : "", e.ref, e.locked ? `Corrects ${e.locked}, which is locked` : "Correction"].map(safe).join(",")))].join("\n");

export function note(b: Book, s: Summary): string {
  const out = [`Spend for ${monthName(b.period)}, checked on ${day(b.today)} ${b.today.slice(0, 4)}`, ""];
  const rows = table(s);
  const fixes = new Set(b.ledger.filter((l) => l.key.startsWith("fix:")).map((l) => l.key)).size;
  const posted = fixes ? `${plural(fixes, "correcting entry is", "correcting entries are")} in the ledger already.` : "Nothing is posted yet.";
  if (!s.now.breaks.length) {
    out.push(`The ledger agrees with the card tool, the travel tool and the HR system. Spend: ${money(s.now.spend)}${s.now.earlier ? `, with ${money(s.now.earlier)} of corrections for an earlier, locked month` : ""}.`);
    if (fixes) out.push(posted);
  } else {
    out.push(`The ledger shows ${money(s.now.spend)}. It is not right yet:`);
    for (const r of rows.filter((x) => x.now.length)) out.push(`- ${CAUSE[r.cause].name}: ${plural(r.now.length, "purchase")}, ${money(total(r.now))}`);
    out.push("", s.ready ? `The draft rules clear all of it. Spend becomes ${money(s.trial.spend)} after ${plural(s.trial.entries.length, "correcting entry", "correcting entries")}. ${posted}`
      : `With the draft rules ${plural(s.trial.breaks.length, "fault")} would be left${s.trial.safe_to_repeat ? "" : ", and a run that is sent again would post twice"}. ${posted}`);
  }
  const moved = s.teams.filter((t) => t.now !== t.then);
  if (moved.length) out.push("", "What it does to the teams:", ...moved.map((t) => `- ${t.team}: ${money(t.now)} becomes ${money(t.then)}`));
  const locked = s.trial.entries.filter((e) => e.locked);
  if (locked.length) out.push("", `${plural(locked.length, "entry", "entries")} for a locked month ${locked.length === 1 ? "goes" : "go"} into ${monthName(b.period)}.`);
  const rules = changed(b.live, b.draft);
  if (rules.length) out.push("", "Rules that change:", ...rules.map((r) => (r === "merchants" ? `- Accounts for ${Object.keys(b.draft.merchants).filter((m) => b.live.merchants[m] !== b.draft.merchants[m]).map((m) => `${m} (${b.draft.merchants[m]})`).join(", ") || "merchants taken out"}` : `- ${RULE[r].question}: ${lower(RULE[r].choices[b.draft[r]])}`)));
  return out.join("\n");
}
