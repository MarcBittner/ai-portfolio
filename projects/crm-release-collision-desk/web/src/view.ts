import type { Best, Report, Workspace } from "./types";

export const money = (n: number): string => "$" + Math.round(n).toLocaleString("en-US");
export const many = (n: number, one: string, more = one + "s"): string => `${n} ${n === 1 ? one : more}`;
export const stem = (path: string): string => path.split("/").pop()!;

export function headline(r: Report, total: number): string {
  if (!r.included.length) return `None of the ${total} changes is in the release.`;
  const what = r.included.length === total ? `All ${total} changes as asked` : many(r.included.length, "change", "changes") + ` of ${total}`;
  if (r.issues.length) {
    const quiet = r.issues.filter((i) => !i.loud).length;
    return `${what}: do not release. ${many(r.issues.length, "thing breaks", "things break")}${quiet ? `, ${r.issues.length === 1 ? "" : quiet === r.issues.length ? "all " : `${quiet} `}without an error message` : ""}.`;
  }
  if (r.verdict === "unsure") return `${what}: not cleared. ${many(r.not_checked.length, "file", "files")} could not be checked.`;
  if (r.over.length) return `${what}: no break found, but ${r.over.join(" and ")} ${r.over.length === 1 ? "has" : "have"} too few hours.`;
  return `${what}: may go. The test week shows no break, and the work fits the hours.`;
}

/** The note that goes to the admins and to the people who asked. */
export function releaseNote(w: Workspace, r: Report, best: Best | null): string {
  const change = (id: string) => w.changes.find((c) => c.id === id)!;
  const known = r.included.filter((id) => w.changes.some((c) => c.id === id));
  const line = (id: string) => `${id} ${change(id).title} (${change(id).owner}${change(id).asked_by ? `, asked by ${change(id).asked_by}` : ""})`;
  const out = w.changes.filter((c) => !r.included.includes(c.id)).map((c) => c.id);
  const same = best && best.included.join() === r.included.join();
  const why = (id: string) => (same ? best.left_out.find((x) => x.id === id)?.why : "") ?? "";
  return [
    headline(r, w.changes.length), "",
    "In this release", ...(known.length ? known.map((id) => `- ${line(id)}`) : ["- nothing"]), "",
    ...(r.fixes.length ? ["File changes that must go live at the same moment", ...r.fixes.map((f) => `- ${f.owner}: ${f.title}, in ${stem(f.file)}`), ""] : []),
    ...(r.issues.length ? ["Still open", ...r.issues.map((i) => `- ${i.title}. ${i.detail}`), ""] : []),
    ...(r.not_checked.length ? ["Not checked", ...r.not_checked.map((n) => `- ${stem(n.file)}: ${n.why}`), ""] : []),
    ...(out.length ? ["Not in this release", ...out.map((id) => `- ${line(id)}${why(id) ? `. ${why(id)}` : ""}`), ""] : []),
    "Hours of work", ...Object.entries(r.hours).map(([n, h]) => `- ${n}: ${+h.used.toFixed(2)} of ${h.has}`), "",
    ...(r.confirm.length ? ["What users will notice next week", ...r.confirm.map((c) => `- ${c.text} (${many(c.records, "record")})`)] : []),
  ].join("\n").trim() + "\n";
}

/** A file picked from disk has lost its folder: put it where the org already has it, else where its kind belongs. */
export function placeFor(name: string, w: Workspace): string {
  const known = [...Object.keys(w.org), ...w.changes.flatMap((c) => Object.keys(c.files))].find((p) => stem(p) === name);
  if (known) return known;
  const object = Object.keys(w.org).map((p) => /objects\/([^/]+)\//.exec(p)?.[1]).find(Boolean) ?? "Record__c";
  if (name.endsWith(".field-meta.xml")) return `salesforce/objects/${object}/fields/${name}`;
  if (name.endsWith(".validationRule-meta.xml")) return `salesforce/objects/${object}/validationRules/${name}`;
  if (name.endsWith(".flow-meta.xml")) return `salesforce/flows/${name}`;
  if (name.endsWith(".tmdl")) return `powerbi/${name}`;
  return `powerautomate/${name}`;
}
