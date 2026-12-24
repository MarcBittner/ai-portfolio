import type { Component, Package } from "./package";
import { kindLabel } from "./package";
import type { Action, Change, Finding, Result } from "./rehearse";

/** Column names turned into their display names where a package knows them. */
export type Names = (logical: string) => string;
export const namesOf = (...packages: (Package | null | undefined)[]): Names => (n) => {
  for (const p of packages) { const l = p?.labels.get(n.toLowerCase()); if (l) return l; }
  return { msnfp_name: "Name", msnfp_noticeofawarddate: "Notice of award date", msnfp_requestid: "Request" }[n] ?? n;
};

const FLOW_FILLER = new Set(["actions", "inputs", "parameters", "else", "triggers", "expression", "host"]);
/** A fact as a person reads it: what it is about, without its value. */
export function factName(fact: string, names: Names): string {
  const [group, ...tail] = fact.split("|"), rest = tail.join("|");
  if (tail[0] === "field") return `Field ${names(tail[1])}`;
  if (tail[0] === "section") return `Section ${group}`;
  switch (group) {
    case "column": return `Column ${names(rest)}`;
    case "filter": return `Filter: ${rest.replace(/[a-z][a-z0-9]*_[a-z0-9_]+/g, (m) => names(m)).replace(/ ge /g, " at least ").replace(/ gt /g, " above ").replace(/ le /g, " at most ").replace(/ lt /g, " below ").replace(/ eq /g, " is ").replace(/ not-null/g, " has a value").replace(/ null/g, " is empty")}`;
    case "sort": return `Sort by ${names(rest)}`;
    case "privilege": return rest;
    case "option": return `Value ${rest}`;
    case "property": return rest;
    case "step": return rest.split("/").filter((p) => !FLOW_FILLER.has(p)).map((p) => p.replace(/_/g, " ")).join(" / ");
    case "definition": return "Definition";
    default: return group;
  }
}
const short = (v: string) => (v.length > 90 ? `${v.slice(0, 87)}...` : v);
export function changeText(c: Change, names: Names): string {
  const name = factName(c.fact, names), group = c.fact.split("|")[0], field = c.fact.split("|")[1] === "field";
  if (group === "definition") return "Definition differs";
  if (group === "privilege") return c.before && c.after ? `${name}: ${c.before} becomes ${c.after}` : `${name} (${c.after ?? c.before})${c.after ? "" : " removed"}`;
  if (field || group === "column" || group === "filter") return c.after === undefined ? `${name} removed` : field && c.before !== undefined ? `${name}: ${c.after}` : name;
  return c.after === undefined ? `${name} removed` : `${name}: ${short(c.after)}`;
}

/** Many changed lines of a flow belong to one step, so a list names the step once. */
export function summary(list: Change[], names: Names, max = 4): string[] {
  const lines = [...new Set(list.map((c) => {
    if (!c.fact.startsWith("step|")) return changeText(c, names);
    const parts = c.fact.slice(5).split("/"), at = parts.lastIndexOf("actions");
    const step = (at >= 0 && parts[at + 1] ? parts[at + 1] : parts[1] ?? parts[0]).replace(/_/g, " ");
    return `Step "${step}"${c.before === undefined ? " added" : c.after === undefined ? " removed" : " changed"}`;
  }))];
  return lines.length > max ? [...lines.slice(0, max), `and ${lines.length - max} more`] : lines;
}

/** Staging installs the new version next to the old one. What still needs a deleted column stops only the step after it. */
export const failure = (result: Result, action: Action) =>
  action === "stage" && result.blockers.every((b) => b.id === "depends") ? "The import goes in, but the upgrade cannot be applied" : "The import fails";

const LEVELS = ["Basic", "Local", "Deep", "Global"];
/** The import takes a privilege away when production's level is above the release's, and gives it back when it is below. */
export function permissions(f: Finding): { taken: number; back: number } {
  const level = (v?: string) => LEVELS.indexOf(v ?? "");
  const release = f.component.facts;
  const taken = f.lost.filter((c) => level(c.after) > level(release[c.fact])).length;
  return { taken, back: f.lost.length - taken };
}

export const place = (c: Component, names: Names) => `${kindLabel(c.kind)}${c.table && c.kind !== "table" ? ` on ${names(c.table)}` : ""}`;

export function headline(f: Finding): string {
  const rows = f.rows === undefined ? "an unknown number of rows" : `${f.rows.toLocaleString("en-US")} ${f.rows === 1 ? "row" : "rows"}`;
  switch (f.kind) {
    case "hidden": return f.hidden.length ? "The release does not reach users" : f.lost.length ? "Production's own change is dropped" : "The unmanaged layer is removed";
    case "kept": return "Production keeps its own change";
    case "privileges": {
      const { taken, back } = permissions(f);
      return taken && back ? "Production's own permission changes are undone" : taken ? "People lose a permission they have today" : "People get back a permission production took away";
    }
    case "clash": {
      const n = f.ifReleaseWins.filter((c) => c.after !== undefined).length;
      return `${n === 1 ? "One option value" : `${n} option values`}, two meanings${n === 1 ? "" : " each"}, ${rows}`;
    }
    case "options": return `An option disappears that ${rows} may use`;
    case "delete": return f.component.kind === "column" || f.component.kind === "table" ? `Deleted with the values of ${rows}` : "Deleted from production";
    case "leftover": return "Stays in production, gone in Test";
    case "above": return `Hidden by ${f.above}`;
    case "setting": return f.value ? (f.status === "open" ? `Needs a number, not "${short(f.value)}"` : `Set to ${short(f.value)} for production`) : f.component.kind === "variable" ? "Has no value for production" : "Has no connection for production";
  }
}
