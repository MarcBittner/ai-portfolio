import { CORPUS, INVENTED_CLAIM, TARGET, TOPICS } from "./corpus";
import { extractFrom, type Claim } from "./extract";
import { ALL_CHECKS, gradeClaim, type Checks, type Reason } from "./grade";

export interface Case { claim: Claim; label: Reason }

export function labelledCases(): Case[] {
  const cases: Case[] = [];
  for (const doc of CORPUS)
    for (const tp of TOPICS)
      for (const claim of extractFrom(doc, tp.id)) {
        if (doc.id === INVENTED_CLAIM.docId && claim.value === INVENTED_CLAIM.value) cases.push({ claim, label: "quote_not_in_source" });
        else if (doc.company !== TARGET) cases.push({ claim, label: "wrong_company" });
        else if (doc.promo) cases.push({ claim, label: "promotional" });
        else if (doc.year < 2024) cases.push({ claim, label: "stale" });
        else {
          cases.push({ claim, label: "ok" });
          cases.push({ claim: { ...claim, quote: claim.quote.replace(/\.$/, "") + ", and they told me it was easy." }, label: "quote_not_in_source" });
        }
      }
  return cases;
}

export function evaluate(checks: Checks = ALL_CHECKS) {
  const cases = labelledCases();
  const docs = CORPUS;
  const got = cases.map((c) => gradeClaim(c.claim, docs, TARGET, checks));
  const classes: Reason[] = ["ok", "quote_not_in_source", "wrong_company", "promotional", "stale"];
  const rows = classes.map((cls) => {
    const n = cases.filter((c) => c.label === cls).length;
    const tp = cases.filter((c, i) => c.label === cls && got[i] === cls).length;
    const predicted = got.filter((g) => g === cls).length;
    return { cls, n, recall: n ? tp / n : 1, precision: predicted ? tp / predicted : 1 };
  });
  return { total: cases.length, rows, pass: rows.every((r) => r.recall === 1 && r.precision === 1) };
}
