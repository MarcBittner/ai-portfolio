import type { ExampleResult, Replay } from "./gates.js";
import type { Patch } from "./rules.js";

export type Review = { by: "language model" | "built-in checks"; findings: string[] };

export function builtInReview(patch: Patch, tests: ExampleResult[], diff: Replay): Review {
  const findings: string[] = [];
  for (const t of tests.filter((t) => !t.passed)) findings.push(`Failing example "${t.name}": got ${t.got}.`);
  if (diff.flagChanges.length) {
    findings.push(`${diff.flagChanges.length} results already reported would change flag. A clinician needs to sign this off.`);
  }
  const rejected = diff.before.rejected - diff.after.rejected;
  if (rejected > 0) findings.push(`${rejected} readings that are rejected today would be reported.`);
  const dropped = diff.before.reported - diff.after.reported;
  if (dropped > 0) findings.push(`${dropped} fewer results reported and billed. Tell finance before the month closes.`);
  if (patch.high !== undefined) findings.push("Check there is an example exactly on the new threshold.");
  if (!findings.length) findings.push("No problems found in the examples or the replay.");
  return { by: "built-in checks", findings };
}

export async function aiReview(spec: string, patch: Patch, tests: ExampleResult[], diff: Replay): Promise<Review> {
  const fallback = builtInReview(patch, tests, diff);
  const url = process.env.LLM_GATEWAY_URL;
  if (!url) return fallback;
  try {
    const res = await fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      signal: AbortSignal.timeout(8000),
      body: JSON.stringify({
        model: process.env.LLM_MODEL ?? "default",
        messages: [
          { role: "system", content: "Review a change to a lab results pipeline. Reply with at most 4 short findings, one per line." },
          {
            role: "user",
            content: JSON.stringify({ spec, patch, tests, before: diff.before, after: diff.after, flagChanges: diff.flagChanges.length }),
          },
        ],
      }),
    });
    if (!res.ok) return fallback;
    const body = (await res.json()) as { choices?: { message?: { content?: string } }[] };
    const findings = (body.choices?.[0]?.message?.content ?? "")
      .split("\n")
      .map((l) => l.replace(/^[-*\d.\s]+/, "").trim())
      .filter(Boolean)
      .slice(0, 4);
    return findings.length ? { by: "language model", findings } : fallback;
  } catch {
    return fallback;
  }
}
