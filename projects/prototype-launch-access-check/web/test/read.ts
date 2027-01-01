import type { Report, Status } from "../src/engine/types";

/** Statuses of read, add, change, remove as one string: k kept, L leak, X locked out, B both, ? not proven. */
const letters: Record<Status, string> = { kept: "k", leak: "L", lockout: "X", both: "B", unproven: "?" };
export const row = (r: Report, table: string, role: string) =>
  r.cells.filter((c) => c.table === table && c.role === role).map((c) => letters[c.status]).join("");
export const count = (r: Report, s: Status) =>
  [...r.cells, ...r.extras].filter((c) => c.status === s).length;
