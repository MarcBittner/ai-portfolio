import { parseContract, parseHistory, parseReport } from "./parse";
import type { Contract, ProviderTerms, Ticket } from "./types";

export const CONTRACT = `
month: 2026-11
timezone: America/Los_Angeles
currency: USD
providers:
  - name: Northnet
    service: Office network
    groups: [Net NOC, Net Field]
    monthly_fee: 10000
    credit_cap_percent: 15
    report_received: 2026-12-03
    dispute_days: 10
    service_hours: { days: [Mon, Tue, Wed, Thu, Fri], from: "08:00", to: "18:00" }
    holidays: [2026-11-26, 2026-11-27]
    pause_reasons: [Awaiting Caller, Awaiting Change]
    reopen_days: 5
    low_volume: { below: 3, misses_allowed: 1 }
    levels:
      P2: { hours: 8, clock: 24x7, credits: [{ below: 95, percent: 4 }, { below: 80, percent: 12 }] }
      P3: { hours: 20, clock: business, credits: [{ below: 90, percent: 5 }] }
    failed_months_before: { P2: 2 }
    plan_after: 3
`;

export function contract(edit: (yaml: string) => string = (y) => y): Contract {
  const parsed = parseContract(edit(CONTRACT));
  if (!parsed.value) throw new Error(JSON.stringify(parsed.problems));
  return parsed.value;
}

export const provider = (): ProviderTerms => contract().providers[0];

/** One line per event: "2026-11-10 17:00:00 | provider | state | On Hold", times in UTC. */
export function history(number: string, lines: string): string {
  return lines
    .trim()
    .split("\n")
    .map((line) => {
      const [at, side, field, value] = line.split("|").map((p) => p.trim());
      return `${number},${at},${side}.user,${side},${field},"${value}"`;
    })
    .join("\n");
}

export const HEAD = "number,at,user,side,field,new_value\n";

export function ticket(lines: string, number = "INC1"): Ticket {
  const parsed = parseHistory(HEAD + history(number, lines));
  if (parsed.problems.length) throw new Error(JSON.stringify(parsed.problems));
  return parsed.value.get(number)!;
}

export function report(rows: string) {
  const parsed = parseReport("provider,number,priority,clock_minutes,met\n" + rows);
  if (parsed.problems.length) throw new Error(JSON.stringify(parsed.problems));
  return parsed.value;
}
