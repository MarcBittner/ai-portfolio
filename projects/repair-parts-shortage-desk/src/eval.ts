import { OFFERS, PARTS } from "./catalog";
import { matchLine } from "./match";

// [kind, line as written, part that should be matched; null = must be left for a person]
export const CASES: [string, string, string | null][] = [
  ["part number", "RB-PAD-TRN-F-CER", "pad-trn-a"],
  ["part number", "hf of spr 41", "oil-spr"],
  ["part number", "vc bat h6 65a", "bat-a"],
  ["part number", "cv-wb-24", "wip-24"],
  ["part number", "TB-SERP-TRN-1710N", "belt-b"],
  ["supplier code", "FL-PAD-TA", "pad-trn-a"],
  ["supplier code", "dd-bat-80f", "bat-c"],
  ["supplier code", "MA-OIL-TB", "oil-trn-b"],
  ["packaging suffix", "HF-OF-TRN-35-EA", "oil-trn-a"],
  ["packaging suffix", "CV-WB-22/PK", "wip-22"],
  ["packaging suffix", "TB-SERP-TRN-1710-BX", "belt-a"],
  ["description", "22 in wiper blade", "wip-22"],
  ["description", "24in wiper", "wip-24"],
  ["description", "oil filter for the sprinter", "oil-spr"],
  ["description", "sprinter brake pads, premium", "pad-spr"],
  ["description", "H7 battery 650 CCA", "bat-e"],
  ["must not guess", "VC-BAT-H6-65", null],
  ["must not guess", "RB-PAD-TRN-F-CE", null],
  ["must not guess", "the pads for the big vans", null],
  ["must not guess", "oil filter for the transit", null],
  ["must not guess", "serpentine belt 1710 mm", null],
  ["must not guess", "tire 265/70R17", null],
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
