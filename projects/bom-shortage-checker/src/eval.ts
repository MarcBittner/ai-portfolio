import { OFFERS, PARTS } from "./catalog";
import { matchLine } from "./match";

// [kind, line as written, part that should be matched; null = must be left for a person]
export const CASES: [string, string, string | null][] = [
  ["part number", "NF-C0402-104K16", "c100n-16"],
  ["part number", "ks7333-33t", "ldo-ks"],
  ["part number", "BP RC0402F10K", "r10k-b"],
  ["part number", "am32f103c8", "mcu"],
  ["supplier code", "PS-220104", "c100n-16"],
  ["supplier code", "vm-usbc16", "usbc"],
  ["supplier code", "RH-55102", "r10k-b"],
  ["packaging suffix", "NF-R0402-1002F-TR", "r10k-a"],
  ["packaging suffix", "KS7333-33T/REEL", "ldo-ks"],
  ["packaging suffix", "BP-LED0603G-CT", "led-g"],
  ["description", "10uF 25V 0805 ceramic cap", "c10u"],
  ["description", "4k7 1% 0402 resistor", "r4k7"],
  ["description", "100nF 50V 0603 capacitor", "c100n-0603"],
  ["description", "green indicator light, 0603", "led-g"],
  ["description", "8 MHz crystal", "xtal"],
  ["must not guess", "NF-C0402-104K1", null],
  ["must not guess", "KS7333-33", null],
  ["must not guess", "10k 0402 resistor", null],
  ["must not guess", "100nF 0402 cap", null],
  ["must not guess", "47uF 100V 1206 capacitor", null],
  ["must not guess", "blue wire, 20 cm", null],
];

export interface EvalRow { kind: string; passed: number; total: number; wrong: number }

export function evaluate(): EvalRow[] {
  const rows = new Map<string, EvalRow>();
  for (const [kind, text, want] of CASES) {
    const got = matchLine(text, PARTS, OFFERS).partId;
    const r = rows.get(kind) ?? { kind, passed: 0, total: 0, wrong: 0 };
    r.total++;
    if (got === want) r.passed++;
    else if (got) r.wrong++;
    rows.set(kind, r);
  }
  return [...rows.values()];
}

if (require.main === module) {
  const rows = evaluate();
  console.table(rows);
  process.exit(rows.some((r) => r.wrong || r.passed < r.total) ? 1 : 0);
}
