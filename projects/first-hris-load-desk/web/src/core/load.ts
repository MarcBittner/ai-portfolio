import type { Desk } from "./desk";
import { money, showDate } from "./dates";
import { ANSWERS_BY, CAUSE, KIND_NAME, ROLE_NAME, SRC_NAME } from "./policy";
import { actual, recState } from "./roster";
import type { Kind, Owned, Person, Policy } from "./types";

export const LOAD_COLUMNS = [
  "person_no", "legal_name", "preferred_name", "division", "role", "type", "start_date", "end_date", "full_time_salary", "fte", "day_rate", "work_email",
  "payroll_no", "supplier_no", "login", "pay_from", "start_from", "division_from",
];
/** One number per person, taken from the first system that has one, so the next export gives the same number again. */
export function personNo(p: Person): string {
  const [src, ...rest] = p.key.split(":");
  if (src !== "sheet") return `${src === "payroll" ? "P" : "C"}-${rest.join(":")}`;
  let h = 2166136261;
  for (const c of p.key) h = Math.imul(h ^ c.codePointAt(0)!, 16777619) >>> 0;
  return `N-${h.toString(36).toUpperCase().padStart(7, "0")}`;
}
/** A cell that starts like a formula would run when the file is opened in a spreadsheet. */
const cell = (v: string) => { const s = /^[=+\-@\t\r]/.test(v) ? `'${v}` : v; return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
export const csv = (rows: string[][]) => rows.map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";

export interface LoadFile {
  divisions: string[]; rows: string[][]; text: string; yearly: number; payrollNow: number;
  differences: { name: string; yearly: number; why: string }[]; fingerprint: Record<string, string>; byHand: string[];
}
type Ready = Pick<Desk, "roster" | "plan">;

const rowOf = (p: Person): string[] => {
  const numbers = (src: string) => p.recs.filter((r) => r.src === src).map((r) => r.no).join(" ");
  return [
    personNo(p), p.name, p.preferred, p.division ?? "", p.role ?? "", p.type ?? "", p.start ?? "", p.end ?? "", p.type === "Contractor" ? "" : (p.rate ?? 0).toFixed(2), p.type === "Contractor" ? "" : String(p.fte),
    p.type === "Contractor" && p.dayRate ? p.dayRate.toFixed(2) : "", p.workEmail ?? "", numbers("payroll"), numbers("ledger"), numbers("logins"), p.from.pay ?? "", p.from.start ?? "", p.from.division ?? "",
  ];
};

export function loadFile({ roster, plan }: Ready, policy: Policy): LoadFile {
  const divisions = plan.divisions.filter((d) => d.verdict === "ready").map((d) => d.id).sort();
  const inside = roster.people.filter((p) => p.division && divisions.includes(p.division) && p.state !== "out");
  const people = inside.filter((p) => !p.held);
  const rows = people.map(rowOf);
  const differences: LoadFile["differences"] = [];
  let yearly = 0, payrollNow = 0;
  for (const p of people) {
    const next = p.type === "Contractor" ? 0 : actual(p);
    const now = p.recs.filter((r) => r.src === "payroll" && recState(r, policy.asOf) !== "ended").reduce((s, r) => s + (r.annual ?? 0), 0);
    yearly += next; payrollNow += now;
    if (Math.abs(next - now) > 1) differences.push({ name: p.name, yearly: next - now, why: p.from.pay === "Answer" ? "answered" : !now ? "not in payroll yet" : p.type === "Contractor" ? "paid by invoice" : `taken from ${p.from.pay}` });
  }
  return {
    divisions, rows, text: csv([LOAD_COLUMNS, ...rows]), yearly: Math.round(yearly * 100) / 100, payrollNow: Math.round(payrollNow * 100) / 100, differences,
    fingerprint: Object.fromEntries(people.map((p, i) => [`${personNo(p)} ${p.name}`, rows[i].join("|")])), byHand: inside.filter((p) => p.held).map((p) => p.name),
  };
}

const FIELD: Record<Owned, string> = { name: "Legal name", division: "Division", type: "Employment type", start: "Start date", pay: "Pay" };
const STOP: Record<Kind, string> = {
  SAME: "Two rows share a name, or an email address, and nothing else agrees; or one system holds two live rows for one person.",
  TWICE: "Live in payroll and the last invoice is more than 14 days after the payroll start.",
  LEFT: "Ended in one system and live in another.",
  GHOST: "Live in payroll and absent from the HR sheet.",
  NOPAY: "Live on the HR sheet, started before the pay day, absent from payroll and the contractor ledger.",
  TYPE: "The HR sheet says employee and only invoices are paid, or the sheet says contractor and payroll pays.",
  PAY: "Yearly pay for the hours worked differs by more than the limit.",
  START: "Start dates differ by more than the limit.",
  DIVISION: "No system gives a known division.",
};

/** Build instructions for the people who will write the import, taken from the rules and answers in force. */
export function buildNotes(desk: Desk, policy: Policy): string {
  const { roster } = desk;
  const list = (s: string[]) => (s.length ? s.map((x) => `- ${x}`).join("\n") : "- None.");
  const answered = Object.values(desk.state.answers).filter((a) => !roster.unused.includes(a.key) && !roster.questions.some((q) => q.key === a.key));
  const settled = roster.people.flatMap((p) => p.settled.map((s) => `${p.name}: ${s.text}`));
  return `# First HRIS load: build instructions

As at ${showDate(policy.asOf)}, for the pay day on ${showDate(policy.payDate)}.

## 1. Which system wins

| Field | Taken from | If empty |
|---|---|---|
${(Object.keys(FIELD) as Owned[]).map((f) => `| ${FIELD[f]} | ${SRC_NAME[policy.owners[f]]} | ${SRC_NAME[policy.owners[f] === "sheet" ? "payroll" : "sheet"]} |`).join("\n")}
| Work email | ${SRC_NAME.logins} | ${SRC_NAME.sheet} |
| Contractor start and day rate | ${SRC_NAME.ledger} | Start: ${SRC_NAME.sheet} |

## 2. Clean before comparing

- Dates: day first. Accept day/month/year, "7 Feb 22", year-month-day and spreadsheet day numbers. Refuse a date that only works month first.
- Pay: compare yearly pay for the hours worked. The HR sheet holds the full-time figure, payroll the paid figure.
- A sheet figure equal to payroll plus ${policy.superRate}% is the same pay with super included. Load the base.
- Names: ignore capitals, accents and punctuation. Compare the first given name and the last surname word.

## 3. Join rows without asking when

- they share a personal email address, and the given name or the surname agrees;
- the surname and a like given name agree, and the start dates are within 7 days;
- the full name and the division agree, and neither system holds that name twice in the division.

Never put two live rows of one system into one person, unless one is an exact copy of the other.

## 4. Stop and ask when

| Question | Stops the load when | Answered by |
|---|---|---|
${(Object.keys(STOP) as Kind[]).map((k) => `| ${KIND_NAME[k]} | ${STOP[k]} | ${ROLE_NAME[ANSWERS_BY[k]]} |`).join("\n")}

Pay limit: ${money(policy.payTolerance)} a year. Start date limit: ${policy.startTolerance} days. Below a limit the winning system is used.
An answer is stored with the values it was given on. If a later export changes one of them, the question opens again.
A division loads whole. At most ${policy.holdPercent}% of it may be held out and paid by hand, and only someone who is known to work here.

## 5. File

One row per person, columns: ${LOAD_COLUMNS.join(", ")}.
Keep payroll_no, supplier_no and login: they are the links the next integrations need.

## 6. Acceptance cases from this data

Settled by rule:
${list(settled)}

Two people, one name:
${list(roster.notes)}

Answered by a person:
${list(answered.map((a) => `${KIND_NAME[a.kind]} ${a.who}: ${a.label}`))}

Still open:
${list(roster.questions.map((q) => q.title))}

## 7. Stop it coming back

${[...new Set(roster.questions.map((q) => q.kind))].map((k) => `- ${CAUSE[k].broken}. ${CAUSE[k].fix}.`).join("\n") || "- Nothing open."}
`;
}
