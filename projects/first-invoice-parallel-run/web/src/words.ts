import type { Contract, Key, Line, Rules } from "./engine";
import type { Book } from "./files";
import type { Candidate, Choices, Fix, Found, goLive } from "./search";

export const RULE: Record<Key, { name: string; ask: string; values: Record<string, string> }> = {
  zone: {
    name: "Days and months end at",
    ask: "In which time zone do you close the month?",
    values: {
      UTC: "midnight UTC", "America/New_York": "midnight New York", "America/Chicago": "midnight Chicago",
      "America/Los_Angeles": "midnight Los Angeles", "Europe/London": "midnight London", "Europe/Berlin": "midnight Berlin",
    },
  },
  clock: {
    name: "Late usage goes to the month it was",
    ask: "When usage arrives late, do you bill it in the month it was used or the month you received it?",
    values: { used: "used", received: "received" },
  },
  copies: {
    name: "A repeated event ID is counted",
    ask: "When the same event ID arrives twice, do you count it once or every time?",
    values: { once: "once", each: "every time" },
  },
  round: {
    name: "Units are rounded up to 1,000",
    ask: "Do you round units up to the next 1,000, and if so per event, per day or per month?",
    values: { none: "never", event: "per event", day: "per day", month: "per month" },
  },
  tiers: {
    name: "Price tiers are",
    ask: "When usage reaches a higher tier, does the lower price apply to all units or only to those above the limit?",
    values: { graduated: "graduated: each band at its price", volume: "volume: all units at the band reached" },
  },
  fee: {
    name: "The platform fee of a part month is",
    ask: "When a customer starts mid-month, do you divide the platform fee by the days in that month or always by 30?",
    values: { actual: "split by the days in the month", thirty: "split by 30 days", full: "charged in full" },
  },
  discount: {
    name: "The discount comes off",
    ask: "Does the contract discount come off usage only, or off the platform fee too?",
    values: { usage: "usage only", all: "usage and platform fee" },
  },
  minimum: {
    name: "The minimum is compared with usage",
    ask: "Do you compare the monthly minimum with usage before or after the discount?",
    values: { after: "after the discount", before: "before the discount" },
  },
};

export const dollars = (cents: number, signed = false) => {
  const sign = cents < 0 ? "-" : signed && cents > 0 ? "+" : "";
  return `${sign}$${(Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
export const monthName = (month: string, length: "long" | "short" = "long") =>
  new Date(`${month}-01T00:00:00Z`).toLocaleDateString("en-US", { month: length, year: "numeric", timeZone: "UTC" });
export const dayName = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const percent = (discount: number) => `${discount / 100}%`;

const rate = (price: number) => `$${(price / 1e6).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 6 })}`;

/** The sums behind one total, so that a reader can do them again by hand. */
export function howMade(line: Line, contract: Contract, rules: Rules): string[] {
  const count = (n: number) => n.toLocaleString("en-US");
  const { tiers, minimum, discount } = contract;
  const parts = rules.tiers === "volume" || !line.units
    ? [{ units: line.units, price: tiers[line.reached].price }]
    : tiers.slice(0, line.reached + 1).map((t, i) => {
        const below = i ? tiers[i - 1].upTo! : 0;
        return { units: Math.min(line.units, t.upTo ?? Infinity) - below, price: t.price };
      });
  const charge = parts.reduce((n, p) => n + p.units * p.price, 0) / 1e7; // cents
  const less = `Less the ${percent(discount)} discount.`, raised = `Raised to the minimum of ${dollars(minimum)}.`;
  const steps = [`${parts.map((p, i) => `${count(p.units)}${i ? "" : " billable units"} at ${rate(p.price)}`).join(" + ")} per 1,000 = ${dollars(Math.round(charge))}.`];
  if (rules.minimum === "before" && charge < minimum) steps.push(raised);
  if (discount) steps.push(less);
  if (rules.minimum === "after" && charge * (1 - discount / 10_000) < minimum) steps.push(raised);
  steps.push(`Usage charge ${dollars(line.usage)}.`);
  const fee = `${line.feeDays}${discount && rules.discount === "all" ? `, less the ${percent(discount)} discount` : ""}`;
  return [steps.join(" "), `Platform fee ${dollars(line.fee)} (${fee}). Total ${dollars(line.total)}.`];
}

export function explain(c: Candidate, contract: Contract): string {
  if (c.fix?.discount !== undefined)
    return `The old invoices use a discount of ${percent(c.fix.discount)}. The contract file says ${percent(contract.discount)}.`;
  if (c.fix?.start) {
    const when = c.others ? `a start date from ${dayName(c.fix.start)} to ${dayName(c.until!)}` : `${dayName(c.fix.start)} as the start date`;
    return `The old invoices fit ${when}. The contract file says ${dayName(contract.start)}.`;
  }
  if (c.fix?.rules) {
    const [key, value] = Object.entries(c.fix.rules)[0] as [Key, string];
    return `The old invoices fit another rule for this account alone. ${RULE[key].name} ${RULE[key].values[value]}.`;
  }
  const which = c.others ? `one of ${c.others + 1} usage events, such as ${c.event!.id}` : `usage event ${c.event!.id}`;
  return c.twice ? `The old invoice counted ${which} twice.` : `The old invoice left out ${which}.`;
}

export function fixLabel(fix: Fix): string {
  if (fix.discount !== undefined) return `Change discount to ${percent(fix.discount)}`;
  if (fix.start) return `Change start to ${dayName(fix.start)}`;
  return "Bill it the old way";
}

/** The text to send: questions while something is open, the agreed list once nothing is. */
export function note(book: Book, found: Found, status: ReturnType<typeof goLive>, choices: Choices, why: (account: string) => string[]): string {
  const lines: string[] = [];
  if (!status.ready) {
    lines.push(`We priced your ${plural(found.total, "old invoice")} again from the raw usage. ${found.matched} ${found.matched === 1 ? "matches" : "match"} to the cent with one set of rules.`);
    const asks = [
      ...status.undecided.map((key) => RULE[key].ask),
      ...status.open.map(({ account, difference }) => {
        const reasons = why(account);
        const gap = `${account}: our total is ${dollars(Math.abs(difference))} ${difference > 0 ? "higher" : "lower"}.`;
        if (!difference) return `${account}: single months differ, although the sum is the same. Can you show us how they were made?`;
        return reasons.length ? `${gap} ${reasons.join(" Or: ")} Is that right?` : `${gap} We found no single reason. Can you show us how this invoice was made?`;
      }),
    ];
    lines.push("", "Before the first invoice goes out we need your answer on:", ...asks.map((a, i) => `${i + 1}. ${a}`));
    return lines.join("\n");
  }
  lines.push(`${status.going} of your accounts can be billed from the new system.`, "", "Rules we will use:");
  for (const e of found.evidence) lines.push(`- ${RULE[e.key].name} ${RULE[e.key].values[e.value]}`);
  const changes = status.accounts.flatMap(({ account, state, difference }) => {
    const contract = book.contracts.get(account)!, choice = choices[account];
    if (state === "fixed" && choice.kind === "fix") {
      if (choice.fix.discount !== undefined) return `- ${account}: discount ${percent(choice.fix.discount)}, not ${percent(contract.discount)}`;
      if (choice.fix.start) return `- ${account}: starts ${dayName(choice.fix.start)}, not ${dayName(contract.start)}`;
      const [key, value] = Object.entries(choice.fix.rules!)[0] as [Key, string];
      return `- ${account}: stays on its own rule. ${RULE[key].name} ${RULE[key].values[value]}`;
    }
    if (state === "ours") return `- ${account}: we bill ${dollars(Math.abs(difference))} ${difference > 0 ? "more" : "less"} than the old invoices did. The old amount was wrong`;
    if (state === "held") return `- ${account}: stays on the old system until its invoice is explained`;
    return [];
  });
  if (changes.length) lines.push("", "Accounts that differ:", ...changes);
  return lines.join("\n");
}

export function goLiveFile(customer: string, rules: Rules, status: ReturnType<typeof goLive>, choices: Choices) {
  const pick = (state: string) => status.accounts.filter((a) => a.state === state);
  return {
    customer,
    rules,
    account_changes: Object.fromEntries(pick("fixed").map(({ account }) => {
      const { fix } = choices[account] as { fix: Fix };
      return [account, { ...(fix.discount !== undefined && { discount_pct: fix.discount / 100 }), ...(fix.start && { start_date: fix.start }), ...(fix.rules && { rules: fix.rules }) }];
    })),
    accepted_differences_cents: Object.fromEntries(pick("ours").map((a) => [a.account, a.difference])),
    stay_on_old_system: pick("held").map((a) => a.account),
  };
}
