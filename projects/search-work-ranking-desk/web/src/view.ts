import type { Kind, Plan, Req, Status, Team, Ticket, Workspace } from "./types";

export const TEAMS: Team[] = ["dev", "content", "claims"];
export const TEAM_NAMES: Record<Team, string> = { dev: "Development", content: "Content", claims: "Claims review" };
export const KIND_NAMES: Record<Kind, string> = {
  title: "Title and meta", merge: "Merge pages", refresh: "Refresh", citation: "Win AI citations", fix: "Technical fix",
  new: "New page", groundwork: "Groundwork",
};
export const STATUS_NAMES: Record<Status, string> = {
  do: "This month", next: "Next in line", held: "On hold", blocked: "Stopped", drop: "Not worth doing",
};

export const num = (n: number) => Math.round(n).toLocaleString("en-US");
export const money = (n: number) => (n < 0 ? "−$" : "$") + num(Math.abs(n));
export const short = (page: string) => {
  const cut = page.replace(/^https?:\/\//, "");
  const [host, ...path] = cut.split("/");
  return `${host.split(".")[0]}/${path.join("/")}`;
};

/** One sentence on what an edit did to the month, so a change is never silent. */
export function changes(before: Plan, after: Plan, requests: { id: string; title: string }[]): string {
  const names = (ids: string[]) => {
    const titles = ids.map((i) => `“${requests.find((r) => r.id === i)?.title ?? i}”`);
    return titles.length > 2 ? `${titles[0]} and ${titles.length - 1} more` : titles.join(", ");
  };
  const inMonth = (p: Plan) => new Set(p.items.filter((i) => i.status === "do").flatMap((i) => i.members));
  const was = inMonth(before), now = inMonth(after);
  const entered = [...now].filter((i) => !was.has(i)), left = [...was].filter((i) => !now.has(i));
  const diff = Math.round(after.totals.month_value) - Math.round(before.totals.month_value);
  const parts: string[] = [];
  if (entered.length) parts.push(`In: ${names(entered)}`);
  if (left.length) parts.push(`Out: ${names(left)}`);
  if (!parts.length) parts.push("The same jobs stay in the month");
  parts.push(diff ? `The month is worth ${money(Math.abs(diff))} ${diff > 0 ? "more" : "less"}` : "Its worth did not change");
  return parts.join(". ") + ".";
}

export function weeks(text: string): number[] {
  // "1,200 1,300" is two weeks in thousands; "120,130" with no space at all is two weeks.
  const spaced = /[\s;]/.test(text.trim());
  const parts = text.split(/[\s;]+/).map((t) => t.replace(/,$/, "")).filter(Boolean)
    .flatMap((t) => (spaced && /^\d{1,3}(,\d{3})+$/.test(t) ? [t.replace(/,/g, "")] : t.split(","))).map(Number);
  if (parts.some((p) => !Number.isFinite(p) || p < 0)) throw new Error("Weekly clicks must be numbers with a space between them.");
  return parts;
}

export const lines = (text: string) => text.split("\n").map((l) => l.trim()).filter(Boolean);

export function nextId(ws: Workspace): string {
  const used = ws.requests.map((r) => Number(/^R-(\d+)$/.exec(r.id)?.[1] ?? 0));
  return `R-${String(Math.max(0, ...used) + 1).padStart(2, "0")}`;
}

export function removeRequest(ws: Workspace, id: string): Workspace {
  return { ...ws, requests: ws.requests.filter((r) => r.id !== id).map((r) => ({ ...r, needs: r.needs?.filter((n) => n !== id) })) };
}

export function editRequest(ws: Workspace, id: string, change: Partial<Req>): Workspace {
  return { ...ws, requests: ws.requests.map((r) => (r.id === id ? { ...r, ...change } : r)) };
}

export function csv(plan: Plan): string {
  // A leading = + - or @ would run as a formula when the file is opened in a spreadsheet.
  const cell = (v: string | number) => {
    const s = typeof v === "string" && /^[=+\-@\t\r]/.test(v) ? `'${v}` : String(v);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const head = ["rank", "status", "id", "request", "promised clicks", "expected clicks", "AI answer views", "worth a month",
    "dev hours", "content hours", "claims hours", "reason"];
  const rows = plan.items.map((i) => [i.rank ?? "", STATUS_NAMES[i.status], i.id, i.title, i.asked, Math.round(i.clicks),
    Math.round(i.views), Math.round(i.value), i.hours.dev, i.hours.content, i.hours.claims, i.reason]);
  return [head, ...rows].map((r) => r.map(cell).join(",")).join("\n") + "\n";
}

export function ticketText(t: Ticket): string {
  const list = (items: string[]) => items.map((i) => `- ${i}`).join("\n");
  return [t.title, `Why: ${t.why}`, `Do: ${t.do}`, t.wording && `${t.signed ? "Wording" : "Proposed wording, not signed by the claims team yet"}:${t.wording.includes("\n") ? "\n" : " "}${t.wording}`,
    `Hours: ${TEAMS.filter((k) => t.hours[k]).map((k) => `${t.hours[k]} ${k}`).join(", ") || "none"}, testing and release included`,
    t.searches.length > 0 && `Searches behind it:\n${list(t.searches)}`, `Accepted when:\n${list(t.accept)}`,
    `Expected: ${t.expect}`, `Checked: ${t.check}`].filter(Boolean).join("\n\n");
}
