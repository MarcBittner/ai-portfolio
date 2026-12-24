import { canDecline, isApproval, kindOf } from "./nodes";
import type { Analysis } from "./rules";
import { list } from "./rules";
import { LEVELS, type Setup, type Workflow } from "./types";

/** The page that goes into the team's library next to the workflow. Everything in it is read from the workflow. */
export function runSheet(wf: Workflow, setup: Setup, a: Analysis): string {
  const stops = a.findings.filter((f) => f.severity === "stop");
  const notes = a.findings.filter((f) => f.severity === "warn");
  const live = wf.nodes.filter((n) => a.trace.reached.has(n.name) && !n.disabled);
  const asks = live.filter(isApproval);
  const cell = (s: string) => s.replace(/\|/g, "\\|").replace(/\n/g, " ");
  return [
    `# ${wf.name}`,
    "",
    `Checked for a go-live on ${setup.goLive}. ${stops.length ? `Not ready: ${stops.length} open problem${stops.length > 1 ? "s" : ""}.` : "No blocking problem found."}`,
    "",
    "## Who is given what",
    "",
    "| Step | Tool | May see | Can be given |",
    "|---|---|---|---|",
    ...a.received.map((r) => `| ${cell(r.node)} | ${cell(r.tool.name)} | ${r.limit ? `Up to ${LEVELS[r.limit].toLowerCase()}` : "Public only"} | ${cell(r.items.map((i) => `${i.name} (${LEVELS[i.level]}${i.ok ? "" : ", not allowed"})`).join(", ") || "nothing from the brief")} |`),
    "",
    "## Who approves",
    "",
    ...(asks.length ? asks.map((n) => `- ${n.name}${canDecline(n) ? ", yes or no" : ", yes only"}`) : ["- Nobody"]),
    "",
    "## When a step fails",
    "",
    ...live.filter((n) => kindOf(n) === "service").map((n) => {
      const what = n.onError === "continueErrorOutput" ? "takes its error exit" : n.onError === "continueRegularOutput" || n.continueOnFail ? "carries on" : "stops the run";
      return `- ${n.name}: ${n.retryOnFail ? `tries ${n.maxTries ?? 3} times, then ` : ""}${what}`;
    }),
    ...(stops.length ? ["", "## Fix before go-live", "", ...stops.map((f) => `- ${f.title}. ${f.why}`)] : []),
    ...(notes.length ? ["", "## Settle by hand", "", ...notes.map((f) => `- ${f.title}. ${f.why}`)] : []),
    "",
    `Test brief fields: ${list(setup.fields.map((f) => f.name))}.`,
    "",
  ].join("\n");
}
