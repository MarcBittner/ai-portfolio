export type Market = Record<string, string>;
export interface Quantity { kind: string; value: number }

const MONTHS: Record<string, number> = { march: 3, "märz": 3 };
const num = (s: string) => Number(s.replace(",", "."));
const N = String.raw`\d+(?:[.,]\d+)?`;

// Longest forms first: a pattern consumes its text so no number is counted twice.
const RULES: [RegExp, (m: string[]) => Quantity[]][] = [
  [/(\d+) lb (\d+) oz/g, (m) => [{ kind: "mass", value: num(m[1]!) * 453.592 + num(m[2]!) * 28.3495 }]],
  [new RegExp(`(${N}) g\\b`, "g"), (m) => [{ kind: "mass", value: num(m[1]!) }]],
  [new RegExp(`(${N}) × (${N}) × (${N}) (in|cm)\\b`, "g"), (m) =>
    m.slice(1, 4).map((v) => ({ kind: "length", value: num(v) * (m[4] === "in" ? 25.4 : 10) }))],
  [new RegExp(`(${N})[ -](in|mm|cm)\\b`, "g"), (m) =>
    [{ kind: "length", value: num(m[1]!) * ({ in: 25.4, mm: 1, cm: 10 } as Record<string, number>)[m[2]!]! }]],
  [/(\d+) p\.m\./g, (m) => [{ kind: "clock", value: num(m[1]!) + 12 }]],
  [/(\d+) Uhr/g, (m) => [{ kind: "clock", value: num(m[1]!) }]],
  [/(March) (\d+), (\d{4})/g, (m) => [{ kind: "date", value: Number(m[3]) * 10000 + MONTHS[m[1]!.toLowerCase()]! * 100 + Number(m[2]) }]],
  [/(\d+)\. (März) (\d{4})/g, (m) => [{ kind: "date", value: Number(m[3]) * 10000 + MONTHS[m[2]!.toLowerCase()]! * 100 + Number(m[1]) }]],
  [new RegExp(`(${N})`, "g"), (m) => [{ kind: "count", value: num(m[1]!) }]],
];

export function quantities(text: string): Quantity[] {
  const found: (Quantity & { at: number })[] = [];
  let rest = text;
  for (const [re, make] of RULES) {
    rest = rest.replace(re, (...args) => {
      const match = args[0] as string;
      const at = args[args.length - 2] as number;
      make(args.slice(0, -2) as string[]).forEach((q, i) => found.push({ ...q, at: at + i / 10 }));
      return "#".repeat(match.length);
    });
  }
  return found.sort((a, b) => a.at - b.at).map(({ kind, value }) => ({ kind, value }));
}

// Prices are set per market on purpose, so only their form is held.
const PRICE_FORM: Record<string, [RegExp, RegExp]> = {
  price: [/^\$\d+$/, /^\d+ €$/],
  "price.note": [/before sales tax/i, /inkl\. MwSt/],
};

const sorted = (s: string) => quantities(s).sort((a, b) => a.kind.localeCompare(b.kind) || a.value - b.value);

export function compareMarkets(us: Market, de: Market): string[] {
  const problems: string[] = [];
  for (const key of new Set([...Object.keys(us), ...Object.keys(de)])) {
    const a = us[key], b = de[key];
    if (a === undefined || b === undefined) {
      problems.push(`${key}: missing`);
      continue;
    }
    if (key !== "path" && (!a.trim() || !b.trim())) problems.push(`${key}: empty`);
    if (key === "lang" || key === "path") continue;
    const form = PRICE_FORM[key];
    if (form) {
      if (!form[0].test(a) || !form[1].test(b)) problems.push(`${key}: wrong price form`);
      continue;
    }
    const x = sorted(a), y = sorted(b);
    const same = x.length === y.length && x.every((q, i) => q.kind === y[i]!.kind && Math.abs(q.value - y[i]!.value) <= q.value * 0.02);
    if (!same) problems.push(`${key}: numbers differ`);
  }
  return problems;
}
