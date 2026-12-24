import type { Inputs, Label, Plan, Product } from "./api";

export const HEADLINE = {
  hold: (name: string) => `Do not list ${name} yet`,
  fix: (name: string) => `Fix access before you list ${name}`,
  ready: (name: string) => `${name} is ready to list`,
};

export const CHIP = { hold: "Hold", fix: "Fix first", ready: "Ready" };

export const short = (table: string): string => table.slice(table.lastIndexOf(".") + 1);

export const LATE_TEAM = "late_project_team";

/** The grant a colleague might run between the review and the change window. */
export function lateGrant(sql: string, product: Product): string {
  const schema = product.tables[0].split(".").slice(0, 2).join(".");
  return `${sql.trimEnd()}\nGRANT USE SCHEMA, SELECT ON SCHEMA ${schema} TO \`${LATE_TEAM}\`;\n`;
}

const csv = (v: string): string => (/[",\n]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v);

/** Adds the steward's decision as a new accepted row, in the column order the file already uses. */
export function decide(columnsCsv: string, product: string, label: Label, category: string): string {
  const header = columnsCsv.replace(/^\uFEFF/, "").split(/\r?\n/).find((l) => l.replaceAll(",", "").trim()) ?? "";
  const values: Record<string, string> = {
    data_product: product, table: label.table, column: label.column, category, status: "Accepted",
    steward: label.steward || "Data steward",
  };
  const row = header.split(",").map((h) => csv(values[h.trim().replaceAll('"', "").toLowerCase()] ?? "")).join(",");
  return `${columnsCsv.trimEnd()}\n${row}\n`;
}

/** Where a run may stop: a step that leaves approved readers cut off is not a place to stop. */
export function stopWarning(plan: Plan, steps: number): string | null {
  const cut = plan.steps[steps - 1]?.cut ?? [];
  return cut.length ? `Do not stop here: ${cut.join("; ")}.` : null;
}

/** A date being typed passes through years such as 0002. Only a whole, plausible one is sent. */
export const wholeDate = (v: string): boolean => /^2\d{3}-\d\d-\d\d$/.test(v);

const KEY = "listing-gate";

export function remember(inputs: Inputs): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(inputs));
  } catch {
    // A full or blocked store only means a reload starts from the sample.
  }
}

export function recall(): Inputs | null {
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    return typeof kept?.files?.sql === "string" && typeof kept.as_of === "string" ? kept : null;
  } catch {
    return null;
  }
}
