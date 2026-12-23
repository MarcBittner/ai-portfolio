/** A developer post built only from what the run did. */
import { Step } from "./connection.js";
import { TOOLS } from "./mcp.js";
import { Recipe, snippet } from "./recipes.js";

export function writeup(r: Recipe, mcpUrl: string, steps: Step[], outcome: string): string {
  const trouble = steps.filter((s) => s.kind !== "ok").map((s) => `- ${s.text}.`);
  return [
    `# ${r.title} with an AI agent and MCP`,
    "",
    `Ask: "${r.ask}".`,
    "",
    "## Tools used",
    ...r.tools.map((n) => `- \`${n}\`: ${TOOLS[n].description.toLowerCase()}`),
    "",
    "## What happened on the last run",
    ...(trouble.length ? trouble : ["- Every call answered 200 the first time."]),
    `- Result: ${outcome}`,
    "",
    "The agent only calls tools. Tokens, refresh and retries stay on the server.",
    "",
    "## Code",
    "```js",
    snippet(r, mcpUrl).trimEnd(),
    "```",
    "",
  ].join("\n");
}
