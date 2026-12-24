import type { Change } from "./changes";
import type { Report } from "./gate";
import { dollars, RULES } from "./rulebook";
import type { Scope } from "./types";

const MAX_LISTED = 50;

export const scopeText = (s: Scope): string => {
  if (!s.areas.length) return "nothing should change";
  const who = [
    s.payType !== "any" && s.payType,
    s.market !== "any" && `${s.market}-Exchange`,
    s.planYear !== "any" && `plan year ${s.planYear}`,
    s.agePricing !== "any" && (s.agePricing === "by age" ? "by-age classes" : "flat classes"),
  ].filter(Boolean);
  return `${s.areas.join(", ")} for ${who.length ? who.join(", ") : "everyone"}`;
};

export async function fingerprint(code: string): Promise<string> {
  if (!globalThis.crypto?.subtle) return "not available on this connection";
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(code));
  return [...new Uint8Array(hash)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function writeRecord(change: Change, code: string, scope: Scope, report: Report, hash: string): string {
  const c = report.counts;
  const passed = (list: Report["own"]) => `${list.filter((t) => t.pass).length} of ${list.length}`;
  const lines = [
    `# ${report.verdict === "ship" ? "Signed off" : "Sent back"}: ${change.title}`,
    "",
    report.headline,
    "",
    ...report.reasons.map((r) => `- ${r}`),
    "",
    `- Declared scope: ${scopeText(change.scope)}`,
    ...(scopeText(scope) === scopeText(change.scope) ? [] : [`- Scope used by the reviewer: ${scopeText(scope)}`]),
    `- Own tests passed: ${passed(report.own)}. Kept tests passed: ${passed(report.kept)}.`,
    `- Census: ${c.people} people, ${c.changed} change, ${c.broken} break a rule, ${c.outside} outside the scope.`,
    `- Code SHA-256: ${hash}`,
  ];
  if (report.newBreaks.length) {
    lines.push("", "## Rule breaks", "");
    for (const b of report.newBreaks.slice(0, MAX_LISTED))
      lines.push(`- ${RULES[b.rule].name} (${RULES[b.rule].source}). ${b.people.slice(0, 4).join(", ")}: ${b.message}${b.exposure ? ` At risk: up to ${dollars(b.exposure)} a year.` : ""}`);
    if (report.newBreaks.length > MAX_LISTED) lines.push(`- and ${report.newBreaks.length - MAX_LISTED} more`);
  }
  if (report.kept.length) lines.push("", "## Tests kept from this review", "", ...report.kept.map((t) => `- [${t.pass ? "x" : " "}] ${t.name}`));
  lines.push("", "## Code reviewed", "", "```ts", code.trimEnd(), "```", "");
  return lines.join("\n");
}
