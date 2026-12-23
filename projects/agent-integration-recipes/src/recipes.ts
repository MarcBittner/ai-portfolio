/** Use cases a builder can run, copy and write up. The agent's plan for each is fixed code; a model only picks which one a request means. */
export type CallTool = (name: string, args: Record<string, string>) => Promise<string>;

export interface Recipe {
  id: string; title: string; ask: string; keywords: string[]; tools: string[];
  /** Body of an async function with `tool(name, args)` in scope; it is both what runs here and what a builder copies. */
  code: string;
}

export const RECIPES: Recipe[] = [
  {
    id: "bugs-to-chat", title: "Post new bugs to the team channel",
    ask: "Tell the engineering channel about today's new bugs",
    keywords: ["bug", "bugs", "issue", "issues", "engineering"],
    tools: ["list_issues", "post_message"],
    code: `const issues = JSON.parse(await tool("list_issues", { label: "bug" }));
const today = issues.filter((i) => i.opened === "today");
const text = today.map((i) => i.id + " " + i.title).join("; ") || "no new bugs";
await tool("post_message", { channel: "engineering", text: "New bugs today: " + text });
return "Posted " + today.length + " bug(s) to #engineering";`,
  },
  {
    id: "ticket-brief", title: "Brief me before I answer a ticket",
    ask: "Brief me on ticket T-88 before I reply",
    keywords: ["ticket", "brief", "support", "reply", "customer"],
    tools: ["get_ticket", "get_account", "post_message"],
    code: `const ticket = JSON.parse(await tool("get_ticket", { id: "T-88" }));
const account = JSON.parse(await tool("get_account", { name: ticket.account }));
const brief = ticket.account + " (" + account.plan + " plan, renews " + account.renews + "): " + ticket.subject;
await tool("post_message", { channel: "support", text: brief });
return brief;`,
  },
  {
    id: "renewal-note", title: "Flag a renewal at risk on the account",
    ask: "Note on the account that the open ticket puts the renewal at risk",
    keywords: ["renewal", "risk", "account", "note", "crm"],
    tools: ["get_ticket", "add_account_note"],
    code: `const ticket = JSON.parse(await tool("get_ticket", { id: "T-88" }));
const note = "Renewal risk: " + ticket.priority + " priority ticket " + ticket.id + " is open (" + ticket.subject + ")";
await tool("add_account_note", { name: ticket.account, note });
return note;`,
  },
];

export const recipeById = (id: string) => RECIPES.find((r) => r.id === id);

export async function runRecipe(r: Recipe, tool: CallTool): Promise<string> {
  const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor as new (...a: string[]) => (t: CallTool) => Promise<string>;
  return new AsyncFunction("tool", r.code)(tool);
}

export function snippet(r: Recipe, mcpUrl: string): string {
  return `// npm install @modelcontextprotocol/sdk   then: node recipe.mjs
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

const client = new Client({ name: "${r.id}", version: "1.0.0" });
await client.connect(new StreamableHTTPClientTransport(new URL("${mcpUrl}")));

async function tool(name, args) {
  const res = await client.callTool({ name, arguments: args });
  if (res.isError) throw new Error(res.content[0].text);
  return res.content[0].text;
}

async function run() {
${r.code.replace(/^/gm, "  ")}
}

console.log(await run());
await client.close();
`;
}
