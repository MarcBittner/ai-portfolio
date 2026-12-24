import { ACCOUNTS, type Team } from "./data";
import type { Check, Effect, Entry, Line, Option, Period, Policy, Rule, Task, Txn, VarianceRow, Vendor } from "./types";

export const usd = (c: number) => (c < 0 ? "-$" : "$") + (Math.abs(c) / 100).toLocaleString("en-US", { minimumFractionDigits: c % 100 ? 2 : 0, maximumFractionDigits: 2 });

const PREPAID = "1400";
const ACCRUED = "2100";
const clean = (s: string) => s.toLowerCase().replace(/\s+\d+$|#\d+/g, "").replace(/[.,]/g, "").trim();
const monthName = (p: string) => new Date(p + "-15T00:00:00Z").toLocaleString("en-US", { month: "long", timeZone: "UTC" });
const lastDay = (p: Period) => (p === "2026-11" ? "2026-11-30" : "2026-12-31");

export function matchVendor(team: Team, rawName: string, rules: Rule[]): Vendor | null {
  const name = clean(rawName);
  const taught = rules.find((r) => r.effect.type === "alias" && r.rawName === name);
  if (taught && taught.effect.type === "alias") {
    const id = taught.effect.vendorId;
    return team.vendors.find((v) => v.id === id) ?? null;
  }
  return team.vendors.find((v) => v.aliases.includes(name)) ?? null;
}

export function likelyVendor(team: Team, rawName: string): Vendor | null {
  const letters = (s: string) => s.replace(/[^a-z]/g, "");
  const target = letters(clean(rawName));
  const isSubsequence = (short: string, long: string) => {
    let i = 0;
    for (const ch of long) if (ch === short[i]) i++;
    return i === short.length;
  };
  const first = clean(rawName).split(/[^a-z]+/)[0] ?? "";
  return team.vendors.find((v) => first.length >= 3 && first[0] === v.name[0].toLowerCase() && isSubsequence(first, letters(v.name.split(" ")[0].toLowerCase())) && target.length > 3) ?? null;
}

const median = (v: number[]) => {
  const s = [...v].sort((x, y) => x - y);
  return Math.round((s[(s.length - 1) >> 1] + s[s.length >> 1]) / 2);
};

export const spreadPct = (v: number[]) => {
  const m = median(v);
  return m ? Math.round((Math.max(...v.map((x) => Math.abs(x - m))) / m) * 100) : 0;
};

const entryLines = (debit: string, credit: string, amount: number): Line[] => [
  { account: debit, debitCents: amount, creditCents: 0 },
  { account: credit, debitCents: 0, creditCents: amount },
];

export interface Decision { vendorId: string | null; topic: string; effect: Effect; by: "person" | "rule" }

export interface Books {
  period: Period;
  policy: Policy;
  rules: Rule[];
  answers: Record<string, Decision>;
}

export interface Result { tasks: Task[]; entries: Entry[] }

function entryFor(period: Period, task: Task, vendor: Vendor, kind: "accrual" | "prepaid", amount: number, by: "agent" | "person"): Entry {
  return {
    id: `${period}:${vendor.id}:${kind}`,
    period,
    vendorId: vendor.id,
    kind,
    memo: kind === "accrual" ? `${vendor.name}: ${monthName(period)} cost not yet billed, dated ${lastDay(period)}` : `${vendor.name}: move 11 of 12 months to prepaid`,
    lines: kind === "accrual" ? entryLines(vendor.account, ACCRUED, amount) : entryLines(PREPAID, vendor.account, amount),
    by,
  };
}

/** One task per thing the team would otherwise have to check by hand. */
export function runClose(team: Team, books: Books): Result {
  const { period, policy, rules, answers } = books;
  const tasks: Task[] = [];
  const entries: Entry[] = [];
  const txns = team.txns[period];
  const ruleFor = (topic: string, vendorId: string | null) => rules.find((r) => r.topic === topic && r.vendorId === vendorId);
  const decided = (id: string, topic: string, vendorId: string | null): { effect: Effect; by: "person" | "rule"; rule?: Rule } | null => {
    if (answers[id]) return answers[id];
    const rule = ruleFor(topic, vendorId);
    return rule ? { effect: rule.effect, by: "rule", rule } : null;
  };

  const excluded = new Set<string>();

  const seen = new Map<string, Txn>();
  for (const t of txns) {
    const vendor = matchVendor(team, t.rawName, rules);
    if (!vendor || t.source === "card") continue;
    const key = `${vendor.id}:${t.cents}:${t.service}`;
    const first = seen.get(key);
    if (!first) { seen.set(key, t); continue; }
    const id = `dup:${t.id}`;
    const same = first.doc === t.doc;
    const task: Task = {
      id, vendorId: vendor.id, cents: t.cents, evidence: [first, t], status: "clear", outcome: "",
      title: `${vendor.name}: two bills of ${usd(t.cents)}`,
      checks: [
        { label: "Same vendor, amount and month", ok: true, detail: `${first.rawName} and ${t.rawName}` },
        { label: "Same invoice number", ok: same, detail: same ? t.doc : `${first.doc} and ${t.doc}` },
      ],
    };
    const d = same ? { effect: { type: "duplicate" } as Effect, by: "rule" as const } : decided(id, "duplicate", vendor.id);
    if (!d) {
      task.status = "waiting";
      task.outcome = "Held until a person says if this is one bill or two";
      task.question = `Invoice numbers ${first.doc} and ${t.doc} differ. Is the second one a duplicate?`;
      task.options = [
        { id: "dup", label: "Duplicate, count it once", effect: { type: "duplicate" } },
        { id: "both", label: "Two real bills", effect: { type: "keepBoth" } },
      ];
      excluded.add(t.id);
    } else if (d.effect.type === "duplicate") {
      excluded.add(t.id);
      task.outcome = same ? "Same invoice in both systems, counted once" : "Marked as a duplicate, counted once";
    } else task.outcome = "Two real bills, both counted";
    if (!same && d && "rule" in d) task.usedRule = d.rule?.text;
    tasks.push(task);
  }

  for (const t of txns) {
    if (t.source === "card" || matchVendor(team, t.rawName, rules)) continue;
    const guess = likelyVendor(team, t.rawName);
    const id = `name:${t.id}`;
    const answer = answers[id];
    const task: Task = {
      id, vendorId: guess?.id ?? null, cents: t.cents, evidence: [t], status: "waiting", outcome: "Left out of the close until the name is confirmed",
      title: `Unknown payee "${t.rawName}"`,
      checks: [
        { label: "Name is on the vendor list", ok: false, detail: "No vendor or alias spells it this way" },
        { label: "A vendor looks similar", ok: !!guess, detail: guess ? guess.name : "None" },
      ],
      question: guess ? `Is "${t.rawName}" the same vendor as ${guess.name}?` : `Who is "${t.rawName}"?`,
      options: [
        ...(guess ? [{ id: "alias", label: `Yes, it is ${guess.name}`, effect: { type: "alias", vendorId: guess.id } as Effect }] : []),
        { id: "new", label: "No, a different one-off vendor", effect: { type: "newVendor" } },
      ],
    };
    if (answer) {
      task.status = "clear";
      task.outcome = "A different vendor: billed as entered, nothing to accrue";
      delete task.question;
      delete task.options;
    }
    tasks.push(task);
  }

  for (const vendor of team.vendors) {
    const rows = txns.filter((t) => !excluded.has(t.id) && matchVendor(team, t.rawName, rules)?.id === vendor.id);
    const bills = rows.filter((t) => t.source !== "card" && t.service === period);
    const recurring = vendor.history.filter((x) => x > 0);
    const usual = recurring.length ? median(recurring) : 0;
    const annual = bills.find((t) => /annual/i.test(t.memo));

    if (annual) {
      const id = `prepaid:${period}:${vendor.id}`;
      const later = annual.cents - Math.round(annual.cents / 12);
      const task: Task = {
        id, vendorId: vendor.id, cents: later, evidence: [annual], status: "clear", outcome: "",
        title: `${vendor.name}: annual bill of ${usd(annual.cents)}`,
        checks: [
          { label: "Memo says it covers a year", ok: true, detail: annual.memo },
          { label: "Team spreads annual bills over 12 months", ok: policy.annualAsPrepaid, detail: policy.annualAsPrepaid ? "Yes" : "No, expensed when billed" },
          { label: "Within the posting limit", ok: later <= policy.limitCents, detail: `${usd(later)} against ${usd(policy.limitCents)}` },
        ],
      };
      const d = decided(id, "annual", vendor.id);
      const ask = !d && (policy.alwaysAsk.includes(vendor.id) || (policy.annualAsPrepaid && later > policy.limitCents));
      if (ask) {
        task.status = "waiting";
        task.outcome = "Waiting for a person";
        task.question = `Move ${usd(later)} to prepaid and keep one month in ${ACCOUNTS[vendor.account]}?`;
        task.options = [
          { id: "prepaid", label: "Yes, spread it over 12 months", effect: { type: "prepaid" } },
          { id: "expense", label: "No, expense it now", effect: { type: "expense" } },
        ];
      } else if (d ? d.effect.type === "prepaid" : policy.annualAsPrepaid) {
        entries.push(entryFor(period, task, vendor, "prepaid", later, d?.by === "person" ? "person" : "agent"));
        task.status = "posted";
        task.outcome = `${usd(later)} moved to prepaid`;
      } else task.outcome = "Expensed as billed";
      if (d && "rule" in d) task.usedRule = d.rule?.text;
      tasks.push(task);
      continue;
    }

    if (bills.length) {
      const total = bills.reduce((n, t) => n + t.cents, 0);
      tasks.push({
        id: `billed:${period}:${vendor.id}`, vendorId: vendor.id, cents: total, evidence: bills, status: "clear",
        title: `${vendor.name}: billed ${usd(total)}`, outcome: "The bill is in the books, nothing to accrue",
        checks: [{ label: "Bill dated or marked for this month", ok: true, detail: bills.map((t) => t.doc).join(", ") }],
      });
      continue;
    }

    const ended = vendor.contract && vendor.contract.ends < `${period}-01`;
    const live = vendor.contract && !ended ? vendor.contract : undefined;
    const estimate = live?.cents ?? usual;
    if (!estimate) continue;
    const spread = spreadPct(recurring);
    const id = `accrual:${period}:${vendor.id}`;
    const proof = !!live || (!ended && spread <= policy.tolerancePct);
    const checks: Check[] = [
      { label: "Signed contract covers this month", ok: !!live, detail: vendor.contract ? `${vendor.contract.note}, ends ${vendor.contract.ends}` : "No contract on file" },
      { label: `Last six months within ${policy.tolerancePct}% of each other`, ok: spread <= policy.tolerancePct, detail: `Largest gap from the middle month: ${spread}%` },
      { label: "Within the posting limit", ok: estimate <= policy.limitCents, detail: `${usd(estimate)} against ${usd(policy.limitCents)}` },
      { label: "Not on the always-ask list", ok: !policy.alwaysAsk.includes(vendor.id), detail: policy.alwaysAsk.includes(vendor.id) ? "The team wants to see this vendor" : "Not listed" },
    ];
    const task: Task = {
      id, vendorId: vendor.id, cents: estimate, checks, status: "waiting", outcome: "Waiting for a person",
      evidence: rows.filter((t) => t.source === "card"),
      title: `${vendor.name}: no bill yet, about ${usd(estimate)}`,
    };
    const listed = policy.alwaysAsk.includes(vendor.id);
    const lookalike = tasks.find((t) => t.id.startsWith("name:") && t.status === "waiting" && t.vendorId === vendor.id);
    if (lookalike) checks.push({ label: "No unmatched bill that looks like theirs", ok: false, detail: `${lookalike.evidence[0].rawName}, ${usd(lookalike.cents)}` });
    let d = decided(id, "accrual", vendor.id);
    if (d?.by === "rule" && listed) d = null;
    const autonomous = proof && estimate <= policy.limitCents && !listed;
    if (lookalike) {
      task.outcome = "Held: answer the payee question first, or this cost may be counted twice";
    } else if (d && d.effect.type === "skip") {
      task.status = "skipped";
      task.outcome = d.by === "rule" ? "No accrual, as the team taught" : "No accrual, decided by a person";
    } else if (d || autonomous) {
      // A rule repeats the method (accrue this vendor), so the amount is this month's estimate.
      const amount = d?.by === "person" && d.effect.type === "accrue" ? d.effect.cents : estimate;
      entries.push(entryFor(period, task, vendor, "accrual", amount, d?.by === "person" ? "person" : "agent"));
      task.status = "posted";
      task.cents = amount;
      task.outcome = `Accrued ${usd(amount)}`;
    } else {
      const three = Math.round(recurring.slice(-3).reduce((n, x) => n + x, 0) / Math.max(1, Math.min(3, recurring.length)));
      task.question = ended
        ? `The contract ended ${vendor.contract!.ends}. Is ${vendor.name} still doing work for you?`
        : `How much should ${monthName(period)} carry for ${vendor.name}?`;
      const options: Option[] = [{ id: "usual", label: `Accrue ${usd(estimate)} (${live ? "contract" : "middle of six months"})`, effect: { type: "accrue", cents: estimate } }];
      if (!live && three !== estimate) options.push({ id: "three", label: `Accrue ${usd(three)} (last three months)`, effect: { type: "accrue", cents: three } });
      options.push({ id: "skip", label: "Do not accrue", effect: { type: "skip" } });
      task.options = options;
      task.allowAmount = true;
    }
    if (d && "rule" in d) task.usedRule = d.rule?.text;
    tasks.push(task);
  }

  const order = { waiting: 0, posted: 1, skipped: 2, clear: 3 };
  tasks.sort((x, y) => order[x.status] - order[y.status]);
  return { tasks, entries };
}

export function reversals(accruals: Entry[], into: Period): Entry[] {
  return accruals.filter((e) => e.kind === "accrual").map((e) => ({
    ...e,
    id: `${into}:${e.vendorId}:reversal`,
    period: into,
    kind: "reversal" as const,
    by: "agent" as const,
    memo: `Reverse the ${monthName(e.period)} accrual now that bills are arriving`,
    lines: e.lines.map((l) => ({ account: l.account, debitCents: l.creditCents, creditCents: l.debitCents })),
  }));
}

export function trueUps(team: Team, accruals: Entry[], rules: Rule[]) {
  return accruals.filter((e) => e.kind === "accrual").flatMap((e) => {
    const bills = team.txns["2026-12"].filter((t) => t.source !== "card" && t.service === e.period && matchVendor(team, t.rawName, rules)?.id === e.vendorId);
    if (!bills.length) return [];
    return [{
      vendor: team.vendors.find((v) => v.id === e.vendorId)!.name,
      accruedCents: e.lines[0].debitCents,
      billedCents: bills.reduce((n, t) => n + t.cents, 0),
    }];
  });
}

/** Cost that belongs to the month: bills and card charges for it, plus what the close posted. */
export function variance(team: Team, period: Period, tasks: Task[], entries: Entry[]): VarianceRow[] {
  const held = new Set(tasks.filter((t) => t.id.startsWith("dup:") && t.status !== "clear").map((t) => t.evidence[1].id));
  const counted = new Set(tasks.filter((t) => t.id.startsWith("dup:") && /counted once/.test(t.outcome)).map((t) => t.evidence[1].id));
  const actual: Record<string, number> = {};
  for (const t of team.txns[period]) {
    if (t.service !== period || held.has(t.id) || counted.has(t.id)) continue;
    actual[t.account] = (actual[t.account] ?? 0) + t.cents;
  }
  for (const e of entries) {
    if (e.period !== period || e.kind === "reversal") continue;
    for (const l of e.lines) {
      if (l.account === PREPAID || l.account === ACCRUED) continue;
      actual[l.account] = (actual[l.account] ?? 0) + l.debitCents - l.creditCents;
    }
  }
  return Object.keys(team.budget).sort().map((account) => ({ account, actualCents: actual[account] ?? 0, budgetCents: team.budget[account] }));
}
