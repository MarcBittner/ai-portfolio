import { COVER } from "./detect";
import type { Review } from "./review";

const WORD = { block: "BLOCK", hold: "NEEDS A PERSON", approve: "APPROVE" };

export function reviewComment(title: string, r: Review): string {
  const lines = [`### Signing path review: ${WORD[r.verdict]}`, "", title, ""];
  if (!r.newRoutes.length) lines.push("No new way for a single identity to sign with a funds key was found.");
  for (const route of r.newRoutes) {
    lines.push(`**New route from \`${route.start}\`** (${route.seen ? "at least one step pages" : "no step pages anyone"})`);
    route.hops.forEach((h, i) => lines.push(`${i + 1}. \`${h.from}\` ${h.text}. Grant: ${h.grants.map((g) => `\`${g}\``).join(", ")}. Alert: ${COVER[h.coverage.status]}.`));
    lines.push("");
  }
  for (const c of r.broken) lines.push(`- Breaks: ${c.label}.`);
  for (const c of r.unmet) lines.push(`- Does not do what it is for: ${c.label}.`);
  for (const b of r.blinded) lines.push(`- Silences rule \`${b.ruleId}\` on an open route from \`${b.start}\`.`);
  for (const u of r.unread) lines.push(`- For a person to check: ${u}.`);
  if (r.openRoutes.length) lines.push("", `Already open before this change: ${r.openRoutes.map((o) => `\`${o.start}\``).join(", ")}.`);
  return lines.join("\n").trim() + "\n";
}
