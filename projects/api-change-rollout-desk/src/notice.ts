import type { Review } from "./types.ts";

export const SYSTEM =
  "You write short change notices from an API platform team to the engineering teams that call the API. Use only the facts given. Do not invent teams, numbers, dates or endpoints. Never say the change is safe or compatible when changes are listed. Write one friendly paragraph of at most 3 sentences that starts by naming every affected team and says what they must change. Plain text.";

export function facts(r: Review): string {
  const breaking = r.findings.filter((f) => f.category === "breaking");
  const lines = [`Breaking changes: ${breaking.length}.`];
  for (const i of r.impact) {
    lines.push(`Affected team: ${i.team}, ${i.callsPerDay} calls per day. What breaks for ${i.team}:`);
    for (const f of i.breaks.slice(0, 3)) lines.push(`- ${f.op}: ${f.detail.replace("[].", "")}`);
  }
  if (!r.impact.length) lines.push("Affected teams: none.");
  if (r.impact.length) lines.push("Old and new versions run side by side until old traffic is zero for 14 days.");
  else lines.push("No consumer team has to do anything.");
  return lines.join("\n");
}

export function templateNotice(r: Review): string {
  const breaking = r.findings.filter((f) => f.category === "breaking").length;
  if (!r.impact.length) return `This change has ${breaking} breaking change(s) and no known caller is affected. No action is needed from consumer teams.`;
  return `This change has ${breaking} breaking change(s) that affect ${r.impact.map((i) => i.team).join(", ")}. Old and new versions run side by side; please move to the new version. The old one is removed only after its traffic is zero for 14 days.`;
}

/** The model's text is shown only if every number and team it names comes from the computed facts. */
export function checkNotice(text: string, r: Review, knownTeams: string[]): string[] {
  const problems: string[] = [];
  const source = facts(r);
  if (!text.trim()) problems.push("empty answer");
  else if (!/[.!?]["')]?$/.test(text.trim())) problems.push("cut off mid-sentence");
  const allowed = new Set(source.match(/\d+/g) ?? []);
  const stated = text.replace(/(\d),(?=\d{3})/g, "$1").match(/\d+/g) ?? [];
  const invented = stated.filter((n) => !allowed.has(n));
  if (invented.length) problems.push(`numbers not in the facts: ${[...new Set(invented)].join(", ")}`);
  const affected = new Set(r.impact.map((i) => i.team));
  for (const t of knownTeams)
    if (!affected.has(t) && text.toLowerCase().includes(t.toLowerCase())) problems.push(`names an unaffected team: ${t}`);
  const missing = [...affected].filter((t) => !text.toLowerCase().includes(t.toLowerCase()));
  if (missing.length) problems.push(`leaves out an affected team: ${missing.join(", ")}`);
  if (r.impact.length && /backwards?[- ]compatible|non[- ]breaking|no action (is )?(needed|required)|safe to (ship|merge)/i.test(text))
    problems.push("claims the change is safe");
  return problems;
}
