import { CATALOG } from "./catalog";
import { matchLine, Status } from "./roomlist";
import { SearchIndex } from "./search";

export const CASES: [string, Status, string | null][] = [
  ["Bath: 85 sq ft porcelain floor tile 12x24 matte gray", "matched", "NG-FT-101"],
  ["Bath: 40 sqft porcelain floor tile 12x24 polished white", "matched", "NG-FT-102"],
  ["Bath: 100 sf ceramic floor tile 12x12 grey", "matched", "HS-FT-201"],
  ["Bath: 60 sq ft glossy white subway tile 3x6", "matched", "NG-WT-301"],
  ["Kitchen: 20 sq ft zellige wall tile sage", "matched", "NG-WT-303"],
  ["Kitchen: 42 sq ft quartz countertop 3cm white", "matched", "NG-CT-401"],
  ["Kitchen: 25 sq ft black granite countertop", "matched", "NG-CT-403"],
  ["Kitchen: 18 sq ft butcher block counter", "matched", "AO-CT-404"],
  ["Living: 410 sq ft engineered white oak plank 7in natural", "matched", "AO-WF-501"],
  ["Hall: 90 sq ft smoked oak plank 5in", "matched", "AO-WF-502"],
  ["Bedroom: 3 gallons paint matte navy", "matched", "HS-PT-604"],
  ["Bedroom: 2 gal eggshell paint warm white", "matched", "HS-PT-601"],
  ["Kitchen: 1 kitchen faucet matte black", "matched", "HS-FA-703"],
  ["Bath: 2 bathroom faucets brushed nickel", "matched", "HS-FA-701"],
  ["Kitchen: 3 pendant lights brushed brass", "matched", "AO-LT-802"],
  ["Bath: 1 double vanity 60in", "matched", "AO-VN-902"],
  ["Kitchen: 3 pendant lights 12in", "review", null],
  ["Living: 4 gallons paint sage green and white", "review", null],
  ["Bath: 50 sq ft white subway tile", "review", null],
  ["Kitchen: 30 sq ft marble backsplash tile", "review", null],
  ["Bath: 2 chrome bathroom faucets", "review", null],
  ["Living: engineered white oak plank 7in natural", "review", null],
  ["Bath: porcelain floor tile 12x24 matte gray, 6 boxes", "review", null],
  ["Garage: 2 ceiling fans", "no match", null],
  ["Kitchen: 1 stainless refrigerator", "no match", null],
  ["Patio: 12 deck screws", "no match", null],
];

export function evaluate() {
  const index = new SearchIndex(CATALOG);
  const rows = CASES.map(([text, want, sku], i) => {
    const got = matchLine(text, i, index);
    return { text, want, got: got.status, sku: got.sku, ok: got.status === want && got.sku === sku };
  });
  const classes = (["matched", "review", "no match"] as Status[]).map((c) => ({
    class: c, total: rows.filter((r) => r.want === c).length, correct: rows.filter((r) => r.want === c && r.ok).length,
  }));
  const wrongSku = rows.filter((r) => r.sku && r.sku !== CASES.find((c) => c[0] === r.text)![2]).length;
  return { classes, wrongSku, pass: wrongSku === 0 && rows.every((r) => r.ok), failures: rows.filter((r) => !r.ok) };
}

if (require.main === module) {
  const r = evaluate();
  console.log(JSON.stringify(r, null, 2));
  process.exit(r.pass ? 0 : 1);
}
