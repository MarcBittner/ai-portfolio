import type { Answer, Hop, PathRow, Report, Verdict } from "./types";

export const GOOD: Verdict[] = ["works", "shut"];
export const isGood = (p: PathRow) => GOOD.includes(p.verdict);

const s = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
export const count = s;

export function headline(r: Report): { tone: "stop" | "look" | "go"; title: string; text: string } {
  const of = (...v: Verdict[]) => r.paths.filter((p) => v.includes(p.verdict)).length;
  const parts: string[] = [];
  const add = (n: number, one: string, many: string) => n && parts.push(`${s(n, one, many)}.`);
  add(of("breaks"), "working path breaks", "working paths break");
  add(of("opens"), "closed path opens", "closed paths open");
  add(of("missing"), "new path does not work yet", "new paths do not work yet");
  add(of("broken"), "path was already broken", "paths were already broken");
  add(of("stays_open"), "path that should be closed was already open", "paths that should be closed were already open");
  add(of("unsure"), "path cannot be answered from this plan", "paths cannot be answered from this plan");
  add(r.findings.filter((f) => f.level === "refused").length, "change will be refused by Azure", "changes will be refused by Azure");
  const text = parts.join(" ");
  if (r.decision === "no_paths")
    return {
      tone: "look",
      title: "No paths are written down yet",
      text: r.unlisted.length ? `This plan changes ${s(r.unlisted.length, "connection", "connections")} between subnets. Mark below what must stay open or closed.` : "Add the paths your business depends on, and the ones that must stay closed.",
    };
  if (r.decision === "stop") return { tone: "stop", title: "Do not apply this plan", text };
  if (r.decision === "look") return { tone: "look", title: "Look at this before you apply", text };
  return { tone: "go", title: "No path on your list stands in the way", text: `All ${s(r.paths.length, "path", "paths")} on your list do what they should. ${r.unlisted.length ? `${s(r.unlisted.length, "other connection", "other connections")} still ${r.unlisted.length === 1 ? "changes" : "change"}, see below.` : ""}`.trim() };
}

export function after(p: PathRow): string {
  const part = p.after.state === "partly" && p.after.starts > 1 ? ` for ${p.after.failing_names.join(", ")}` : p.after.state === "partly" ? " for some addresses" : "";
  const words: Record<Verdict, string> = {
    works: p.new ? "Works" : "Stays open",
    shut: "Stays closed",
    breaks: `Breaks${part}`,
    opens: `Opens${part}`,
    missing: "Does not work",
    broken: "Still broken",
    stays_open: "Still open",
    unsure: "Cannot tell",
  };
  return words[p.verdict];
}

export const today = (a: Answer) => ({ open: "Open", closed: "Closed", partly: "Partly open", unknown: "Cannot tell", absent: "Not there yet" })[a.state];

/** Paths that need attention first, in the order they were written otherwise. */
export const sorted = (paths: PathRow[]) => [...paths].sort((a, b) => Number(isGood(a)) - Number(isGood(b)));

export const sameHop = (h: Hop, others: Hop[]) => others.some((o) => o.text === h.text && o.at === h.at);

export const short = (address: string) => address.replace(/^(aws|azurerm)_/, "");
