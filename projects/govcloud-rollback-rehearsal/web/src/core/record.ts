import { backReason, type Report } from "./rehearse.ts";
import type { Check, Proposal } from "./rewrite.ts";
import type { Bundle, Failure } from "./types.ts";

export interface Applied {
  object: string;
  title: string;
  found: string;
  label: string;
}

export interface Rewrite {
  proposal: Proposal;
  checks: Check[];
  blockers: Failure[];
  /** who wrote it, in words */
  source: string;
  cleanUp: string;
}

export async function fingerprints(b: Bundle): Promise<string[]> {
  if (!globalThis.crypto?.subtle) return ["not available: the page was not opened over https"];
  return Promise.all(
    Object.entries(b).map(async ([name, text]) => {
      const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
      return `${name}: sha256 ${[...new Uint8Array(hash)].map((x) => x.toString(16).padStart(2, "0")).join("")}`;
    }),
  );
}

const cellText = (s: string) => s.replaceAll("|", "\\|").replaceAll("\n", " ");

export function changeRecord(r: Report, prints: string[], applied: Applied[], rewrite: Rewrite | null, when: string): string {
  const out: string[] = [
    `# Change record: ${r.to} into ${r.destination.name}`, "",
    `- Rehearsed: ${when}, with ${r.db.engine}`,
    `- Running now: ${r.from}`,
    `- Result: **${r.verdict.go ? "GO" : "HOLD"}**. ${r.verdict.headline} ${r.verdict.reason}`,
    "- Approved by: ____________________", "",
    "## Steps and way back (CM-4, CP-10)", "",
    `| Step | Applies | Arrives | ${r.from} can come back |`, "|---|---|---|---|",
    ...r.steps.map((s) => `| ${s.label} | ${cellText(s.applies.join(", "))} | ${s.arrival} | ${s.arrival === "not reached" ? "not reached" : s.back.ok ? (s.back.proven ? "yes" : "not proven") : `no: ${cellText(backReason(s.back, r.from))}`} |`), "",
  ];
  out.push("## Open findings", "");
  if (!r.findings.length) out.push("None.");
  for (const f of r.findings) out.push(`- ${f.kind === "stop" ? "Stops the sync" : "Wrong for the destination"} at ${r.steps[f.step].label}: ${f.object}: ${f.title}. Found: \`${f.found}\`. Controls: ${f.controls.join(", ")}.`);
  out.push("");
  if (applied.length) {
    out.push("## Values to change in the chart before the sync (CM-3)", "");
    for (const a of applied) out.push(`- ${a.object}: \`${a.found}\`. ${a.label}.`);
    out.push("");
  }
  if (rewrite) {
    out.push("## Migration, rewritten so that the old release can come back", "", `${rewrite.source}. Checks:`, "");
    for (const c of rewrite.checks) out.push(`- [${c.ok ? "x" : " "}] ${c.label}`);
    if (r.destination.migrationsAppliedIn.length)
      out.push("", `The original files already ran in ${r.destination.migrationsAppliedIn.join(" and ")}. Keep these versions in a migration location that only this destination reads. Otherwise Flyway stops there with a checksum mismatch.`);
    out.push("", "```sql", rewrite.proposal.expand.trim(), "```", "");
    if (rewrite.proposal.contract) {
      out.push(`### Clean-up for a later release: ${rewrite.cleanUp}`, "", `Run it only when ${r.from} is no longer the way back.`);
      for (const w of new Set(rewrite.blockers.map((b) => b.workload))) out.push(`First move ${w} to the new columns. It is not part of this release, and it fails after the clean-up.`);
      out.push("", "```sql", rewrite.proposal.contract.trim(), "```", "");
    }
  }
  if (r.notes.length) out.push("## Notes", "", ...r.notes.map((n) => `- ${n}`), "");
  out.push("## Not checked", "", ...(r.unchecked.length ? r.unchecked : []).map((n) => `- ${n}`),
    "- Anything that only shows in the real cluster: capacity, network policy, IAM permissions, timing on full-size tables.", "",
    "## Files this is based on", "", ...prints.map((p) => `- ${p}`), "",
    "The control numbers are a hint for the reviewer. They are not an audit opinion.");
  return `${out.join("\n")}\n`;
}
