import type { Team } from "./types";

/** An invented team of nine that builds an analytics product on share-offering data. */
const can = (...s: string[]) => Object.fromEntries(s.map((x) => [x, "can" as const]));
export const sample: Team = {
  today: "2026-06-15",
  meetings: 0.2,
  people: [
    { name: "Ira", role: "Back end", skills: can("access rights", "deal data", "API"), support: 0.3, supportSkill: "deal data", awayFrom: 0, awayDays: 0, goal: "" },
    { name: "Ben", role: "Back end", skills: can("API", "deal data"), support: 0, supportSkill: "", awayFrom: 0, awayDays: 0, goal: "access rights" },
    { name: "Sol", role: "Back end", skills: can("pipelines", "API"), support: 0.2, supportSkill: "pipelines", awayFrom: 0, awayDays: 0, goal: "" },
    { name: "Mika", role: "Back end", skills: can("pipelines"), support: 0, supportSkill: "", awayFrom: 15, awayDays: 5, goal: "API" },
    { name: "Noor", role: "Front end", skills: can("charts", "screens"), support: 0.2, supportSkill: "screens", awayFrom: 0, awayDays: 0, goal: "" },
    { name: "Lev", role: "Front end", skills: can("screens"), support: 0, supportSkill: "", awayFrom: 0, awayDays: 0, goal: "charts" },
    { name: "Dana", role: "Front end", skills: can("screens"), support: 0, supportSkill: "", awayFrom: 5, awayDays: 5, goal: "" },
    { name: "Tess", role: "Test", skills: can("testing"), support: 0, supportSkill: "", awayFrom: 0, awayDays: 0, goal: "" },
    { name: "Omar", role: "Test", skills: can("testing"), support: 0, supportSkill: "", awayFrom: 0, awayDays: 0, goal: "pipelines" },
  ],
  projects: [
    { id: "screens", name: "New analytics screens", promised: 35, to: "All clients, at the summer release" },
    { id: "mcp", name: "Data access for clients' AI tools (MCP)", promised: 40, to: "Three pilot clients" },
    { id: "feed", name: "Deal feed clean-up", promised: null, to: "" },
    { id: "licence", name: "Licences per dataset", promised: 50, to: "Sales, for the autumn renewals" },
  ],
  tasks: [
    { id: "chart-swap", project: "screens", title: "Replace the chart library", skill: "charts", days: 7, needs: [], optional: false },
    { id: "league", project: "screens", title: "Rebuild the bank ranking figures", skill: "deal data", days: 6, needs: [], optional: false },
    { id: "views-api", project: "screens", title: "API for saved views", skill: "API", days: 4, needs: [], optional: false },
    { id: "peer-set", project: "screens", title: "Comparable-deal sets", skill: "deal data", days: 5, needs: [], optional: true },
    { id: "slides", project: "screens", title: "Export charts to slides", skill: "charts", days: 5, needs: ["chart-swap"], optional: true },
    { id: "deal-page", project: "screens", title: "New deal page", skill: "screens", days: 6, needs: ["chart-swap", "views-api"], optional: false },
    { id: "parity", project: "screens", title: "Compare new figures with the old reports", skill: "testing", days: 4, needs: ["league", "deal-page", "peer-set", "slides"], optional: false },
    { id: "mcp-server", project: "mcp", title: "MCP server and sign-in", skill: "API", days: 5, needs: [], optional: false },
    { id: "mcp-tools", project: "mcp", title: "Deal search tools for the MCP server", skill: "deal data", days: 4, needs: ["mcp-server"], optional: false },
    { id: "mcp-check", project: "mcp", title: "Check the client's licence on each call", skill: "access rights", days: 4, needs: ["mcp-server", "licence-model"], optional: false },
    { id: "mcp-log", project: "mcp", title: "Log who read which dataset", skill: "pipelines", days: 3, needs: ["mcp-server"], optional: false },
    { id: "mcp-test", project: "mcp", title: "Try to read data without a licence", skill: "testing", days: 3, needs: ["mcp-tools", "mcp-check", "mcp-log"], optional: false },
    { id: "licence-model", project: "licence", title: "Licence rules per dataset", skill: "access rights", days: 5, needs: [], optional: false },
    { id: "licence-move", project: "licence", title: "Move today's contracts to the new rules", skill: "access rights", days: 4, needs: ["licence-model"], optional: false },
    { id: "licence-admin", project: "licence", title: "Licence screen for the sales team", skill: "screens", days: 5, needs: ["licence-model"], optional: false },
    { id: "licence-bill", project: "licence", title: "Usage figures for billing", skill: "pipelines", days: 4, needs: ["mcp-log"], optional: false },
    { id: "licence-test", project: "licence", title: "Test old and new contracts side by side", skill: "testing", days: 4, needs: ["licence-move", "licence-admin", "licence-bill"], optional: false },
    { id: "feed-gaps", project: "feed", title: "Fill gaps in withdrawn deals", skill: "deal data", days: 5, needs: [], optional: false },
    { id: "feed-alert", project: "feed", title: "Alert when a price feed is late", skill: "pipelines", days: 4, needs: [], optional: false },
  ],
  history: [
    [3, 3], [5, 6], [2, 2], [4, 7], [6, 7], [3, 4], [5, 5], [8, 10], [2, 3], [4, 4], [3, 3], [5, 8], [6, 6], [4, 5], [2, 2], [5, 6], [3, 5], [4, 4], [7, 8], [3, 3],
  ].map(([estimate, actual], i) => ({ title: `Task ${i + 1} of the last quarter`, estimate, actual })),
};
