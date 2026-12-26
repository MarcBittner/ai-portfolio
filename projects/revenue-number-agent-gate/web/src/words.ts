import type { Cause, Result } from "./api.ts";

export function usd(n: number, signed = false): string {
  const size = Math.abs(n);
  const text = "$" + size.toLocaleString("en-US", size > 0 && size < 1 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { maximumFractionDigits: 0 });
  return (n < 0 ? "−" : signed ? "+" : "") + text;
}
export const count = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

export function headline(r: Result): string {
  const { crm, billing } = r.totals, { all, wrong } = r.firms;
  if (!all) return "No firm has a running subscription on this day.";
  if (!wrong) return "CRM and billing agree on monthly revenue, firm by firm.";
  const firms = `${wrong} of ${all} firms ${wrong === 1 ? "is" : "are"} wrong.`;
  if (!billing) return `CRM has ${usd(crm)} of monthly revenue, billing has none. ${firms}`;
  const percent = (100 * Math.abs(crm - billing)) / Math.abs(billing);
  if (percent < 0.05) return `CRM and billing give the same monthly revenue. But ${firms}`;
  return percent < 2 ? `CRM and billing are only ${percent.toFixed(1)}% apart on monthly revenue. But ${firms}`
    : `CRM and billing are ${percent.toFixed(0)}% apart on monthly revenue. ${firms}`;
}

const gap = (r: Result) => Math.abs(r.totals.crm - r.totals.billing);

const NAMED: Record<string, string> = { crm: "the CRM", billing: "billing", ledger: "the ledger" };

/** One sentence under the headline: what the last step changed, or why the total cannot be trusted. */
export function answer(now: Result, before: Result | null): string {
  const stopped = now.loads.filter((l) => l.problem);
  if (stopped.length) return `Agents that read ${stopped.map((l) => NAMED[l.system]).join(" or ")} are stopped: ${stopped.map((l) => l.problem).join("; ")}.`;
  if (before && now.firms.wrong < before.firms.wrong) {
    const start = `${count(before.firms.wrong - now.firms.wrong, "more firm is", "more firms are")} right, and the gap`;
    return gap(now) > gap(before) + 0.5
      ? `${start} grew from ${usd(gap(before))} to ${usd(gap(now))}. The errors had hidden each other in the total.`
      : `${start} went from ${usd(gap(before))} to ${usd(gap(now))}.`;
  }
  if (!now.firms.wrong) return now.firms.all ? "An agent may use the CRM's number for each of them." : "";
  const small = gap(now) < 0.02 * Math.abs(now.totals.billing);
  return `${small ? "The errors hide each other in the total. " : ""}Agents work firm by firm, so they would act on the wrong numbers.`;
}

export function bars(start: number, causes: Cause[]): { from: number; to: number }[] {
  let at = start;
  return causes.map((c) => {
    const next = at + c.amount, bar = { from: Math.min(at, next), to: Math.max(at, next) };
    at = next;
    return bar;
  });
}

const FIELDS: Record<string, string[]> = {
  ended: ["status", "end_date"], start_date: ["start_date"], currency: ["currency"], period: ["period"], price: ["price"], seats: ["seats"],
  layer_period: ["price", "period"], layer_currency: ["price", "currency"],
};
export const NAMES: Record<string, string> = {
  status: "status", end_date: "end", start_date: "start", currency: "currency", period: "billed each", price: "price a seat", seats: "seats",
};
export const fieldsOf = (cause: string) => FIELDS[cause] ?? [];

export const noteOf = (cause: string, note: string) =>
  note || (cause === "not_billed" ? "Active in the CRM, no billing record." : cause === "not_in_crm" ? "Billed, no CRM account." : "");

export function dueDay(now: string, days: number): string {
  const d = new Date(`${now.slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return `${days} days from now`;
  d.setUTCDate(d.getUTCDate() + days);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

export function notice(c: Cause, now: string): string {
  const out = [`To: ${c.owner}`, `Contract breach: ${c.title}`, "", `${count(c.firms.length, "firm")}, ${usd(Math.abs(c.amount))} a month in total.`, ""];
  for (const f of c.firms) {
    const values = fieldsOf(c.id).map((k) => `${NAMES[k]}: CRM ${f.crm[k] || "none"}, billing ${f.billing[k] || "none"}`);
    const told = f.sent && c.fix_days !== null ? `First told on ${dueDay(f.sent, 0)}, due by ${dueDay(f.sent, c.fix_days)}` : "";
    out.push(`- ${f.firm} (${f.id}), ${usd(f.amount, true)} a month. ${[...values, noteOf(c.id, f.note).replace(/\.$/, ""), told].filter(Boolean).join(". ")}`);
  }
  if (c.fix_days !== null && c.firms.some((f) => !f.sent)) out.push("", `The contract gives ${count(c.fix_days, "day")}, so please correct it at the source by ${dueDay(now, c.fix_days)}.`);
  out.push("", "Until then, agents that need both systems to agree on each firm leave these firms alone.");
  return out.join("\n");
}

export function setLoad(loads: string, system: string, at: string): string {
  return loads.split("\n").map((l) => (l.split(",")[0].trim() === system ? `${system},${at}` : l)).join("\n");
}
