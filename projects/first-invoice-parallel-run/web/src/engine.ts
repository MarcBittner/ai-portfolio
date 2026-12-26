export const OPTIONS = {
  zone: ["UTC", "America/New_York", "America/Chicago", "America/Los_Angeles", "Europe/London", "Europe/Berlin"],
  clock: ["used", "received"],
  copies: ["once", "each"],
  round: ["none", "event", "day", "month"],
  tiers: ["graduated", "volume"],
  fee: ["actual", "thirty", "full"],
  discount: ["usage", "all"],
  minimum: ["after", "before"],
} as const;

export type Key = keyof typeof OPTIONS;
export type Rules = { [K in Key]: (typeof OPTIONS)[K][number] };
export const KEYS = Object.keys(OPTIONS) as Key[];

export const STANDARD: Rules = {
  zone: "UTC", clock: "used", copies: "once", round: "none",
  tiers: "graduated", fee: "actual", discount: "usage", minimum: "after",
};

export interface Tier { upTo: number | null; price: number } // price in millionths of a dollar per 1,000 units
export interface Contract {
  account: string;
  start: string;
  fee: number; // cents
  discount: number; // hundredths of a percent
  minimum: number; // cents
  tiers: Tier[];
}
export interface UsageEvent { id: string; account: string; used: number; received: number; units: number }
export interface Line { units: number; reached: number; feeDays: string; fee: number; usage: number; total: number }

const QUARTER = 900_000;
const DAY = 86_400_000;
const formats = new Map<string, Intl.DateTimeFormat>();
const offsets = new Map<string, number>();

// Every zone in use changes its clock on a quarter hour, so one lookup serves the whole quarter.
function localDay(at: number, zone: string): number {
  const slot = Math.floor(at / QUARTER);
  const key = `${zone}${slot}`;
  let offset = offsets.get(key);
  if (offset === undefined) {
    let format = formats.get(zone);
    if (!format) {
      format = new Intl.DateTimeFormat("en-US", {
        timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric",
      });
      formats.set(zone, format);
    }
    const part = Object.fromEntries(format.formatToParts(slot * QUARTER).map((p) => [p.type, Number(p.value)]));
    offset = Date.UTC(part.year, part.month - 1, part.day, part.hour, part.minute) - slot * QUARTER;
    offsets.set(key, offset);
  }
  return Math.floor((at + offset) / DAY);
}

const upToThousand = (units: number) => Math.ceil(units / 1000) * 1000;

/** Billable units by month ("2026-11") for one account's events. */
export function meter(events: UsageEvent[], rules: Pick<Rules, "zone" | "clock" | "copies" | "round">): Map<string, number> {
  let counted = events;
  if (rules.copies === "once") {
    const first = new Map<string, UsageEvent>();
    for (const e of events) {
      const had = first.get(e.id);
      if (!had || e.received < had.received) first.set(e.id, e);
    }
    counted = [...first.values()];
  }
  const days = new Map<number, number>();
  for (const e of counted) {
    const day = localDay(rules.clock === "used" ? e.used : e.received, rules.zone);
    days.set(day, (days.get(day) ?? 0) + (rules.round === "event" ? upToThousand(e.units) : e.units));
  }
  const months = new Map<string, number>();
  for (const [day, units] of days) {
    const month = new Date(day * DAY).toISOString().slice(0, 7);
    months.set(month, (months.get(month) ?? 0) + (rules.round === "day" ? upToThousand(units) : units));
  }
  if (rules.round === "month") for (const [month, units] of months) months.set(month, upToThousand(units));
  return months;
}

function toCents(top: bigint, bottom: bigint): number {
  return Number((2n * top + bottom) / (2n * bottom));
}

export function daysIn(month: string): number {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number, 0)).getUTCDate();
}

/** One invoice from billable units. Undefined when the contract starts after the month. */
export function priceUnits(c: Contract, units: number, month: string, rules: Rules, length = daysIn(month)): Line | undefined {
  const startMonth = c.start.slice(0, 7);
  if (startMonth > month) return undefined;

  let feeTop = BigInt(c.fee), feeBottom = 1n, feeDays = "full month";
  if (startMonth === month && rules.fee !== "full") {
    const active = length - Number(c.start.slice(8)) + 1;
    const basis = rules.fee === "actual" ? length : 30;
    const charged = Math.min(active, basis);
    feeTop *= BigInt(charged);
    feeBottom = BigInt(basis);
    if (charged < basis) feeDays = `${charged} of ${basis} days`;
  }
  const kept = BigInt(10_000 - c.discount);
  if (rules.discount === "all") {
    feeTop *= kept;
    feeBottom *= 10_000n;
  }
  const fee = toCents(feeTop, feeBottom);

  // units x price is in billionths of a dollar; one cent is ten million of them.
  let charge = 0n;
  let reached = 0;
  let below = 0;
  for (const [index, tier] of c.tiers.entries()) {
    const top = tier.upTo ?? Infinity;
    if (rules.tiers === "graduated") charge += BigInt(Math.max(0, Math.min(units, top) - below)) * BigInt(tier.price);
    if (units > below) reached = index;
    below = top;
  }
  if (rules.tiers === "volume") charge = BigInt(units) * BigInt(c.tiers[reached].price);
  const minimum = BigInt(c.minimum) * 10_000_000n;
  let scaled: bigint;
  if (rules.minimum === "before") scaled = (charge > minimum ? charge : minimum) * kept;
  else scaled = charge * kept > minimum * 10_000n ? charge * kept : minimum * 10_000n;
  const usage = toCents(scaled, 100_000_000_000n);
  return { units, reached, feeDays, fee, usage, total: fee + usage };
}

export function price(c: Contract, events: UsageEvent[], month: string, rules: Rules): Line | undefined {
  return priceUnits(c, meter(events, rules).get(month) ?? 0, month, rules);
}
