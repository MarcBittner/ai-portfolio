import { CHECKS, type Listing, type Recipe, type Sku } from "./checks";
import { AUDIT_DAY_7, decide, type Advice, type Measured, type Rule, type Team } from "./rule";

export const pct = (x: number) => `${(x * 100).toFixed(1)}%`;
export const says = (r: Recipe | null, skus: Sku[]) => r && Object.keys(r).length ? Object.entries(r).map(([id, n]) => `${n} × ${skus.find((s) => s.id === id)?.name ?? id}`).join(" + ") : "nothing";
export const LABEL = Object.fromEntries([...CHECKS.map((c) => [c.name, c.label.toLowerCase()]), ["barcode", "barcode unknown"]]) as Record<string, string>;

const TEXT: Record<string, string> = {
  weight: "weight: listing grams lie between 0.95 x goods and 1.10 x goods + 30 g",
  count: "count: the number of units in the title equals the number of units in the link, part by part when parts are named; no pack word means 1",
  variant: "variant: the title names each variant in the link and no other",
  price: "price: listing price lies between 0.6 and 1.4 times the sum of the unit prices",
};

/** A build spec: the rule, the states, the stop line, and one acceptance case for each listing on the desk. */
export function spec(rule: Rule, team: Team, m: Measured, a: Advice, cases: Listing[], skus: Sku[]): string {
  const missing = rule.missing === "person" ? "A check without data sends the listing to a person." : "A check without data is skipped.";
  return `# Link a channel listing to stock without a person

## Data
Listing: title (text), barcode (text or empty), grams (number or empty), price (number or empty), sold (whole number)
Link: map of sku_id to units taken from stock for one sale. Units are whole numbers of 1 or more.

## Rule
1. Barcode of a unit: propose 1 of that SKU. Barcode of a case: propose the units in that case. Unknown or empty barcode: send to a person.
${rule.on.map((c, i) => `${i + 2}. Check ${TEXT[c]}`).join("\n") || "2. No further check."}
${rule.on.length + 2}. All checks agree: link. One is against: send to a person and name the check. ${missing}

## States
new -> linked_by_rule | with_person
with_person -> linked_by_person
linked_by_rule -> linked_by_person
linked_by_person -> with_person (undo)
Each change of a link adds a stock entry: units sold so far x (new link - old link). Entries are never edited.

## Success and stop
Measured on ${m.total} listings opened by hand: ${m.alone} linked by the rule, ${m.wrong} wrong (${pct(a.rate)}), true rate at most ${pct(a.upper)} (95% sure).
Limit: ${team.limit}% wrong links. Work for people: ${a.hours.toFixed(1)} of ${team.hours} hours a day.
Day 7: open ${AUDIT_DAY_7} links the rule made. Switch the rule off at ${a.kill} or more wrong.

## Acceptance cases
| title | barcode | grams | price | result |
|---|---|---|---|---|
${cases.map((l) => {
    const d = decide(l, skus, rule);
    const result = d.alone ? `link ${says(d.recipe, skus)}` : `person: ${d.because.map((b) => LABEL[b]).join(", ")}`;
    return `| ${l.title.replace(/\|/g, "\\|")} | ${l.barcode || "empty"} | ${l.grams ?? "empty"} | ${l.price ?? "empty"} | ${result} |`;
  }).join("\n")}
`;
}
