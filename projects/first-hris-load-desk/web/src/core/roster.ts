import { changed, type Answers } from "./answers";
import { days, isIso, money, showDate } from "./dates";
import { match, type Doubt } from "./match";
import { ANSWERS_BY, SRC_NAME, WORKS_HERE } from "./policy";
import { plain } from "./read";
import type { Data, Hold, Kind, Option, Person, Policy, Question, Rec, Roster, Src, SystemCount } from "./types";

export const FORTNIGHTS = 26;
const LEAVE_DAYS = 20, WORK_DAYS = 260;
const INVOICE_STILL_LIVE = 45, LAST_INVOICE_GRACE = 14;

type State = "active" | "later" | "ended" | "absent";
const full = (r: Rec) => `${r.name.given} ${r.name.surname}`.trim();
const hours = (fte: number) => (fte === 1 ? "full time" : `${Math.round(fte * 100)}% of full time`);
export const actual = (p: { rate?: number; fte: number }) => (p.rate ?? 0) * p.fte;

export function recState(r: Rec, asOf: string): State {
  if (r.src === "logins") return r.enabled ? "active" : "ended";
  if (r.end && r.end < asOf) return "ended";
  if (r.src === "ledger") return r.last && days(r.last, asOf) <= INVOICE_STILL_LIVE ? "active" : "ended";
  return r.start && r.start > asOf ? "later" : "active";
}

/** The row that speaks for one system: a live row before an ended one, then the later one. */
function pick(recs: Rec[], src: Src, asOf: string): Rec | undefined {
  const rank = (r: Rec) => (recState(r, asOf) === "ended" ? "0" : "1") + (src === "ledger" || src === "logins" ? r.last ?? "" : r.start ?? "");
  return recs.filter((r) => r.src === src).reduce<Rec | undefined>((best, r) => (!best || rank(r) >= rank(best) ? r : best), undefined);
}
const keyOf = (recs: Rec[], asOf: string) => (pick(recs, "payroll", asOf) ?? pick(recs, "ledger", asOf) ?? pick(recs, "sheet", asOf) ?? recs[0]).id;
const live = (recs: Rec[], asOf: string) => recs.some((r) => r.src !== "logins" && recState(r, asOf) !== "ended");

export function buildRoster(data: Data, policy: Policy, answers: Answers, holds: Record<string, Hold>): Roster {
  const { asOf } = policy;
  const used = new Set<string>();
  const questions: Question[] = [];
  const m = match(data.recs);

  /** Returns the choice when the answer still rests on the same evidence, else files the question. */
  const ask = (q: Omit<Question, "role" | "minutes">): { choice: string; value?: string } | null => {
    const a = answers[q.key];
    if (a) {
      used.add(q.key);
      const diff = changed(a.evidence, q.evidence);
      if (!diff.length && (a.choice === "own" || q.options.some((o) => o.id === a.choice))) return a;
      questions.push({ ...q, role: ANSWERS_BY[q.kind], minutes: policy.minutes[q.kind], reopened: { was: a.label, changes: diff } });
      return null;
    }
    questions.push({ ...q, role: ANSWERS_BY[q.kind], minutes: policy.minutes[q.kind] });
    return null;
  };

  let groups = m.groups;
  const groupOf = (r: Rec) => groups.find((g) => g.includes(r))!;
  const divisionOf = (g: Rec[]) => {
    const order: Src[] = policy.owners.division === "sheet" ? ["sheet", "payroll", "ledger", "logins"] : ["payroll", "sheet", "ledger", "logins"];
    for (const s of order) { const r = pick(g, s, asOf); if (r?.division) return { id: r.division, src: s }; }
    return undefined;
  };
  const yearly = (g: Rec[]) => pick(g, "payroll", asOf)?.annual ?? pick(g, "sheet", asOf)?.annual ?? 0;
  const facts = (r: Rec) =>
    [`${SRC_NAME[r.src]} ${r.no}`, full(r), r.division ?? "no division", r.start ? `from ${showDate(r.start)}` : "no start date", r.emails.join(" and ") || "no email"].join(", ");

  const openDoubts: { d: Doubt; key: string }[] = [];
  for (const d of m.doubts) {
    const x = groupOf(d.a), y = groupOf(d.b);
    if (x === y || (!live(x, asOf) && !live(y, asOf))) continue;
    const key = `SAME|${[d.a.id, d.b.id].sort().join("|")}`;
    const pays = [yearly(x), yearly(y)].filter(Boolean);
    const got = ask({
      key, kind: "SAME", people: [], who: full(d.a), divisions: [...new Set([x, y].filter((g) => live(g, asOf)).map((g) => divisionOf(g)?.id).filter((v): v is string => !!v))],
      title: `${full(d.a)}: one person or two?`, why: d.why, atRisk: pays.length ? Math.min(...pays) / FORTNIGHTS : 0,
      options: [
        { id: "same", label: "One person", effect: "The rows become one record. Anything they disagree on is asked next." },
        { id: "two", label: "Two people", effect: "Two records are loaded, each with its own number, and never joined again." },
      ],
      evidence: { "First row": facts(d.a), "Second row": facts(d.b) },
    });
    if (got?.choice === "same") groups = [...groups.filter((g) => g !== x && g !== y), [...x, ...y]];
    else if (!got) openDoubts.push({ d, key });
  }

  const people: Person[] = [];
  const loginsToClose: Roster["loginsToClose"] = [];
  for (const g of groups) {
    const doubtKeys = openDoubts.filter(({ d }) => g.includes(d.a) || g.includes(d.b)).map((o) => o.key);
    if (!live(g, asOf)) {
      const ended = g.map((r) => (r.src === "logins" ? undefined : r.end ?? r.last)).filter((e): e is string => !!e).sort().pop();
      for (const r of g) if (r.src === "logins" && r.enabled) {
        const why = g.every((o) => o.src === "logins") ? "No system knows this person" : ended && r.last && r.last > ended ? `Left ${showDate(ended)}, and signed in after that on ${showDate(r.last)}` : `Left ${showDate(ended)}, login still works`;
        loginsToClose.push({ login: r.no, who: full(r), why });
      }
      continue;
    }
    people.push(person(g, doubtKeys));
  }

  function person(g: Rec[], doubtKeys: string[]): Person {
    const key = keyOf(g, asOf);
    const S = pick(g, "sheet", asOf), P = pick(g, "payroll", asOf), C = pick(g, "ledger", asOf), D = pick(g, "logins", asOf);
    const st = (r?: Rec): State => (r ? recState(r, asOf) : "absent");
    const on = (r?: Rec) => st(r) === "active" || st(r) === "later";
    const nameSrc = policy.owners.name === "payroll" ? P ?? S ?? C : S ?? P ?? C;
    const div = divisionOf(g);
    const p: Person = {
      key, name: full(nameSrc!), preferred: S?.name.preferred ?? (S && plain(S.name.given) !== plain(nameSrc!.name.given) ? S.name.given : ""), recs: g, division: div?.id, role: S?.role, fte: 1,
      workEmail: D?.workEmail ?? S?.workEmail, state: "in", startsLater: false, held: !!g.find((r) => holds[r.id]), from: { name: SRC_NAME[nameSrc!.src] }, settled: [], jobs: [], open: [...doubtKeys],
    };
    if (div) p.from.division = SRC_NAME[div.src];

    const payrollRate = P?.annual !== undefined ? { rate: P.annual / (P.fte ?? S?.fte ?? 1), fte: P.fte ?? S?.fte ?? 1 } : undefined;
    const sheetRate = S?.annual !== undefined ? { rate: S.annual, fte: S.fte ?? 1 } : undefined;
    const paid = payrollRate ? actual(payrollRate) : sheetRate ? actual(sheetRate) : 0;
    const run = paid / FORTNIGHTS;
    const say = (q: { kind: Kind; title: string; why: string; atRisk: number; options: Option[]; evidence: Record<string, string>; input?: Question["input"] }) => {
      const k = `${q.kind}|${key}`;
      const skip = p.held && !WORKS_HERE.has(q.kind);
      const got = skip ? null : ask({ key: k, people: [key], who: p.name, divisions: p.division ? [p.division] : [], ...q });
      if (!got && !skip) p.open.push(k);
      return got;
    };
    const ends = { "Payroll ends": P ? showDate(P.end) : "not in payroll", "HR sheet ends": S ? showDate(S.end) : "not on the sheet" };

    let basis: "employee" | "contractor" = on(P) ? "employee" : on(C) ? "contractor" : S?.type === "Contractor" ? "contractor" : "employee";
    const gone = () => { p.state = "out"; };
    const unsure = () => { p.state = "open"; };

    const waits = doubtKeys.length > 0 && !(S && (on(P) || on(C)));
    if (!waits && (((on(P) || on(C)) && st(S) === "ended") || (!on(P) && !on(C) && on(S) && (P || C)))) {
      const endedIn = on(P) || on(C) ? S! : P ?? C!;
      const liveIn = on(P) ? "Payroll still pays them" : on(C) ? `The last invoice came on ${showDate(C!.last)}` : "The HR sheet still lists them";
      const last = endedIn.end && endedIn.end < asOf ? endedIn.end : endedIn.last;
      const got = say({
        kind: "LEFT", title: `${p.name}: left, or still here?`, atRisk: on(C) && !on(P) ? 0 : run,
        why: `${endedIn.src === "ledger" ? "The last invoice was" : `${SRC_NAME[endedIn.src]} says the last day was`} ${showDate(last)}. ${liveIn}.${D?.last ? ` Last sign-in ${showDate(D.last)}.` : ""}`,
        options: [
          { id: "left", label: `Left on ${showDate(last)}`, effect: on(P) ? `Not loaded. Saves ${money(run)} in the first pay run.` : on(C) ? "Not loaded. Finance stops the invoices and checks the later ones." : "Not loaded, and not put back on pay." },
          { id: "here", label: "Still here", effect: on(P) || on(C) ? `Loaded${on(P) ? " and paid" : " as a contractor"}. The end date on the HR sheet is removed.` : `Loaded${run ? ` and paid ${money(run)} a fortnight` : ""}. The end date in ${SRC_NAME[endedIn.src]} was wrong.` },
        ],
        evidence: { ...ends, ...(C ? { "Contractor ledger": st(C) === "ended" ? "no recent invoice" : "invoicing" } : {}) },
      });
      if (!got) unsure();
      else if (got.choice === "left") {
        gone();
        if (on(P)) p.jobs.push(`Payroll: end number ${P!.no} (${p.name}) on ${showDate(last)}`);
        if (on(C)) p.jobs.push(`Finance: stop invoices from supplier ${C!.no} (${p.name}) and check those after ${showDate(last)}`);
        if (!on(P) && !on(C)) p.jobs.push(`People: add the end date ${showDate(last)} to the HR sheet (${p.name})`);
      } else if (!on(P) && !on(C) && P) p.jobs.push(`Payroll: reopen number ${P.no} (${p.name})`);
    }

    if (waits) {
      // "One person or two?" has to be answered first: a missing row here may be the other half of that question.
      unsure();
    } else if (p.state !== "in") {
      // Whether they still work here comes first.
    } else if (on(P) && on(C) && (!P!.start || !C!.last || days(P!.start, C!.last) > LAST_INVOICE_GRACE)) {
      const got = say({
        kind: "TWICE", title: `${p.name}: on payroll and still sending invoices`, atRisk: run,
        why: `Payroll has paid this person since ${showDate(P!.start)}. The last invoice came on ${showDate(C!.last)}.`,
        options: [
          { id: "payroll", label: "On payroll now", effect: `Loads as an employee. Invoices from ${C!.no} stop.` },
          { id: "invoice", label: "Still a contractor", effect: `Loads as a contractor. Payroll ${P!.no} is closed, and ${money(run)} a fortnight stops.` },
        ],
        evidence: { "Payroll number": P!.no, "On payroll from": showDate(P!.start), "Supplier number": C!.no, "Purchase order ends": showDate(C!.end) },
      });
      if (got?.choice === "payroll") { basis = "employee"; p.jobs.push(`Finance: stop invoices from supplier ${C!.no} (${p.name})`); }
      if (got?.choice === "invoice") { basis = "contractor"; p.jobs.push(`Payroll: close number ${P!.no} (${p.name}) and check what was paid since ${showDate(P!.start)}`); }
    } else if (on(P) && !S) {
      const got = say({
        kind: "GHOST", title: `${p.name}: paid, but not on the HR sheet`, atRisk: run,
        why: `Payroll number ${P!.no} has been paid since ${showDate(P!.start)}. ${D ? `There is a login, last used ${showDate(D.last)}.` : "There is no login either."}`,
        options: [
          { id: "real", label: "Works here", effect: `Loaded from payroll at ${money(run)} a fortnight.` },
          { id: "stop", label: "Does not work here", effect: `Not loaded. ${money(run)} a fortnight stops, and past pay has to be checked.` },
        ],
        evidence: { "Payroll number": P!.no, "On payroll from": showDate(P!.start), "HR sheet": "not listed" },
      });
      if (!got) unsure();
      else if (got.choice === "stop") { gone(); p.jobs.push(`Payroll: stop number ${P!.no} (${p.name}) and check every payment since ${showDate(P!.start)}`); }
    } else if (on(S) && !P && !C && !(S!.start && S!.start > policy.payDate)) {
      const got = say({
        kind: "NOPAY", title: `${p.name}: on the HR sheet, and nobody pays them`, atRisk: run,
        why: `Started ${showDate(S!.start)}. Not in payroll and not in the contractor ledger.${D?.last ? ` Last sign-in ${showDate(D.last)}.` : ""}`,
        options: [
          { id: "real", label: "Works here", effect: run ? `Loaded, and paid ${money(run)} on ${showDate(policy.payDate)} for the first time.` : "Loaded. Pay is asked next if it is missing." },
          { id: "not", label: "Never started, or left", effect: "Not loaded." },
        ],
        evidence: { "HR sheet": `${S!.type ?? "no type"} from ${showDate(S!.start)}`, Payroll: "not listed", "Contractor ledger": "not listed" },
      });
      if (!got) unsure();
      else if (got.choice === "not") { gone(); p.jobs.push(`People: take ${p.name} off the HR sheet`); }
      else p.jobs.push(`Payroll: set up ${p.name} from ${showDate(S!.start)}`);
    } else if (S?.type && ((S.type === "Contractor" && on(P) && !on(C)) || (S.type !== "Contractor" && on(C) && !on(P)))) {
      const byInvoice = on(C);
      const got = say({
        kind: "TYPE", title: `${p.name}: employee or contractor?`, atRisk: (sheetRate ? actual(sheetRate) : paid) / FORTNIGHTS,
        why: byInvoice ? `The HR sheet says ${S.type}. The only payments are invoices, the last on ${showDate(C!.last)}.` : "The HR sheet says Contractor. Payroll pays a salary.",
        options: [
          { id: "employee", label: "Employee", effect: byInvoice ? "Loaded on the salary from the HR sheet. Payroll sets them up and invoices stop." : "Loaded as payroll has them." },
          { id: "contractor", label: "Contractor", effect: byInvoice ? "Loaded on the day rate. No salary, leave or super." : "Loaded without pay. Payroll closes the number." },
        ],
        evidence: { "HR sheet type": S.type, "Paid by": byInvoice ? `invoices from ${C!.no}` : `payroll number ${P!.no}` },
      });
      if (got) {
        basis = got.choice as typeof basis;
        if (byInvoice && basis === "employee") p.jobs.push(`Payroll: set up ${p.name}, and finance stops supplier ${C!.no}`);
        if (!byInvoice && basis === "contractor") p.jobs.push(`Payroll: close number ${P!.no} (${p.name})`);
      }
    }

    p.startsLater = !on(C) && [S, P].filter(Boolean).every((r) => st(r) === "later");
    if (p.state === "out") { p.open = [...doubtKeys]; return p; }

    if (!p.division) {
      const got = say({
        kind: "DIVISION", title: `${p.name}: which division?`, why: "No system gives a division this page knows.", atRisk: 0,
        options: data.divisions.map((d) => ({ id: d.id, label: d.id, effect: `Loaded with ${d.id}.` })), evidence: { Division: "none" },
      });
      if (got) { p.division = got.choice; p.from.division = "Answer"; }
    }

    const typed = policy.owners.type === "sheet" ? [S, P] : [P, S];
    const staff = typed.map((r) => (r?.type !== "Contractor" ? r : undefined));
    p.type = basis === "contractor" ? "Contractor" : staff.find((r) => r?.type)?.type ?? "Permanent";
    p.from.type = p.type === "Contractor" ? SRC_NAME[on(C) ? "ledger" : "sheet"] : SRC_NAME[(staff.find((r) => r?.type) ?? P ?? S)!.src];
    p.end = [S, P].map((r) => r?.end).find((e) => e && e >= asOf);
    if (basis === "contractor") {
      p.dayRate = C?.dayRate;
      p.start = C?.start ?? S?.start;
      p.from.start = SRC_NAME[C?.start ? "ledger" : "sheet"];
      p.from.pay = C ? SRC_NAME.ledger : "";
      return p;
    }

    const own = policy.owners.start === "payroll" ? P?.start ?? S?.start : S?.start ?? P?.start;
    p.start = own;
    p.from.start = SRC_NAME[own === (policy.owners.start === "payroll" ? P?.start : S?.start) ? policy.owners.start : policy.owners.start === "payroll" ? "sheet" : "payroll"];
    const gap = S?.start && P?.start ? Math.abs(days(S.start, P.start)) : 0;
    const earlier = g.some((r) => r.src === "payroll" && r !== P && r.start === S?.start);
    if (!own || (gap > policy.startTolerance && !earlier)) {
      const leave = (gap / 365) * LEAVE_DAYS * (paid / WORK_DAYS);
      const got = say({
        kind: "START", title: `${p.name}: ${own ? "two start dates" : "no start date"}`, atRisk: 0,
        why: own ? `They are ${gap} days apart. That is about ${money(leave)} of annual leave, and a different date for long service leave.` : "No system has a start date that can be read.",
        options: [
          ...(P?.start ? [{ id: "payroll", label: `Payroll: ${showDate(P.start)}`, effect: "Leave balances stay as payroll has them." }] : []),
          ...(S?.start ? [{ id: "sheet", label: `HR sheet: ${showDate(S.start)}`, effect: "Payroll works the leave balance out again." }] : []),
        ],
        input: { kind: "date", label: "Date on the signed contract" },
        evidence: { "Payroll start": showDate(P?.start), "HR sheet start": showDate(S?.start) },
      });
      if (got) { p.start = got.choice === "own" ? got.value : got.choice === "payroll" ? P!.start : S!.start; p.from.start = "Answer"; }
    } else if (gap && !earlier) p.settled.push({ text: `Start dates ${gap} ${gap === 1 ? "day" : "days"} apart, taken from ${p.from.start}`, yearly: 0 });

    pay();
    return p;

    function pay() {
      const take = (v: { rate: number; fte: number }, from: string) => { p.rate = Math.round(v.rate * 100) / 100; p.fte = v.fte; p.from.pay = from; };
      const x = payrollRate, y = sheetRate;
      if (x && y) {
        const a = actual(x), sameHours = x.fte === y.fte;
        if (Math.abs(a - actual(y)) <= 1) return take(x, SRC_NAME.payroll);
        if (x.fte !== 1 && Math.abs(a - y.rate) <= 1) { p.settled.push({ text: "The HR sheet shows part-time pay, payroll the same amount", yearly: 0 }); return take(x, SRC_NAME.payroll); }
        if (sameHours && Math.abs(x.rate * (1 + policy.superRate / 100) - y.rate) <= 5) {
          p.settled.push({ text: `The HR sheet figure includes ${policy.superRate}% super, the base is ${money(x.rate)}`, yearly: 0 });
          return take(x, SRC_NAME.payroll);
        }
        const gapYear = Math.abs(a - actual(y));
        if (gapYear <= policy.payTolerance) {
          const o = policy.owners.pay === "payroll" ? x : y;
          p.settled.push({ text: `Pay differs by ${money(gapYear)} a year, taken from ${SRC_NAME[policy.owners.pay]}`, yearly: actual(o) - a });
          return take(o, SRC_NAME[policy.owners.pay]);
        }
        const show = (v: { rate: number; fte: number }) => `${money(v.rate)}, ${hours(v.fte)}`;
        const fortnight = (v: { rate: number; fte: number }) => `Pays ${money(actual(v) / FORTNIGHTS)} a fortnight.`;
        const got = say({
          kind: "PAY", title: `${p.name}: two pay figures`, atRisk: gapYear / FORTNIGHTS,
          why: sameHours ? `Payroll and the HR sheet are ${money(gapYear)} a year apart. The signed letter decides.` : `The yearly rate or the hours differ, which makes ${money(gapYear)} a year. The signed letter decides.`,
          options: [
            { id: "payroll", label: `Payroll: ${show(x)}`, effect: `${fortnight(x)} Nothing changes for them.` },
            { id: "sheet", label: `HR sheet: ${show(y)}`, effect: `${fortnight(y)} That is ${money(gapYear / FORTNIGHTS)} ${actual(y) > a ? "more" : "less"} than now.` },
          ],
          input: { kind: "money", label: "Full-time salary on the signed letter" },
          evidence: { "Payroll pay": show(x), "HR sheet pay": show(y) },
        });
        if (!got) return take(policy.owners.pay === "payroll" ? x : y, "Not settled");
        if (got.choice === "own") return take({ rate: Number(got.value), fte: x.fte }, "Answer");
        take(got.choice === "sheet" ? y : x, "Answer");
        if (got.choice === "sheet") p.jobs.push(`Payroll: change ${p.name} to ${show(y)}`);
        return;
      }
      if (x) return take(x, SRC_NAME.payroll);
      if (y) return take(y, SRC_NAME.sheet);
      if (p.state === "open") return;
      const got = say({
        kind: "PAY", title: `${p.name}: no pay figure`, atRisk: 0, why: "Neither payroll nor the HR sheet has an amount that can be read.", options: [],
        input: { kind: "money", label: "Full-time salary on the signed letter" }, evidence: { "Payroll pay": "none", "HR sheet pay": "none" },
      });
      if (got) take({ rate: Number(got.value), fte: P?.fte ?? S?.fte ?? 1 }, "Answer");
    }
  }

  const byGroup = (r: Rec) => people.find((p) => p.recs.includes(r));
  for (const { d, key } of openDoubts) {
    const q = questions.find((x) => x.key === key)!;
    q.people = [...new Set([byGroup(d.a)?.key, byGroup(d.b)?.key].filter((k): k is string => !!k))];
  }

  const here = people.filter((p) => p.state !== "out" && !p.startsLater);
  const boss = new Map(here.map((p) => [p.key, p.key]));
  const root = (k: string): string => (boss.get(k) === k ? k : root(boss.get(k)!));
  for (const q of questions) if (q.kind === "SAME" && q.people.length === 2 && q.people.every((k) => boss.has(k))) boss.set(root(q.people[1]), root(q.people[0]));
  const sure = new Set(here.filter((p) => p.state === "in").map((p) => root(p.key)));
  // Two halves that each wait on the same question are still at least one person.
  for (const q of questions) if (q.kind === "SAME") for (const k of q.people) if (boss.has(k)) sure.add(root(k));

  const systems = (["sheet", "payroll", "ledger", "logins"] as Src[]).map((src): SystemCount => {
    const rows = data.recs.filter((r) => r.src === src && !r.shared && recState(r, asOf) === "active");
    const hit = new Set<string>(), extraNames: string[] = [];
    for (const r of rows) {
      const p = here.find((h) => h.recs.includes(r));
      if (!p || hit.has(p.key)) extraNames.push(full(r));
      else hit.add(p.key);
    }
    const absent = here.filter((p) => !hit.has(p.key));
    const design = absent.filter((p) => (src === "payroll" && p.type === "Contractor") || (src === "ledger" && p.type !== "Contractor" && !p.recs.some((r) => r.src === "ledger")));
    return { src, says: rows.length, extra: extraNames.length, byDesign: design.length, missing: absent.length - design.length, extraNames, missingNames: absent.filter((p) => !design.includes(p)).map((p) => p.name), roster: here.length };
  });

  people.sort((a, b) => (a.division ?? "").localeCompare(b.division ?? "") || a.name.localeCompare(b.name));
  return {
    people, questions, systems, low: sure.size, high: here.length, loginsToClose,
    notes: m.apart.map((n) => `${n}: two people with one name. Each has separate rows in at least two systems, so nobody is asked.`),
    unused: Object.keys(answers).filter((k) => !used.has(k)),
  };
}

export const validInput = (kind: "money" | "date", v: string) => (kind === "date" ? isIso(v) && v >= "1950-01-01" && v < "2100-01-01" : /^\d+(\.\d{1,2})?$/.test(v) && Number(v) > 0 && Number(v) < 5_000_000);
