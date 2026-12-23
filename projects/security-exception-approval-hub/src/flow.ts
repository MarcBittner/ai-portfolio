import type { NewRequest, RunStep, SecurityRequest, Sensitivity } from "./types.js";

export const HOUR = 3_600_000;
export const DAY = 24 * HOUR;

export const FLOW = {
  name: "Route a security request",
  trigger: "When an item is created in the Security Requests list",
  actions: [
    { name: "Check the form", type: "Condition" },
    { name: "Score the risk", type: "Compose", rule: "Restricted data, more than 30 days, or a High severity incident" },
    { name: "Create ticket", type: "HTTP", retry: { count: 3, interval: "PT20S" }, onFailure: "Alert the Security channel" },
    { name: "Start approval: analyst", type: "Approval", dueHours: { "Incident report": 4, default: 24 } },
    { name: "Start approval: CISO", type: "Approval", runIf: "high risk" },
    { name: "Write decision to Approval History", type: "SharePoint create item" },
  ],
  dataRule: "Justification text leaves Microsoft 365 only when the data is Internal.",
} as const;

export function validate(input: NewRequest): string[] {
  const errors: string[] = [];
  if (!["Policy exception", "Access request", "Incident report"].includes(input.type)) errors.push("Pick a request type.");
  if (!["Internal", "Confidential", "Restricted"].includes(input.sensitivity)) errors.push("Pick a data sensitivity.");
  if (!["Low", "Medium", "High"].includes(input.severity)) errors.push("Pick a severity.");
  if (!input.title || input.title.trim().length < 5 || input.title.length > 120) errors.push("Title needs 5 to 120 characters.");
  if (!input.system || !input.system.trim() || input.system.length > 80) errors.push("Name the system.");
  if (!input.justification || input.justification.trim().length < 20 || input.justification.length > 800)
    errors.push("Justification needs 20 to 800 characters.");
  if (input.type !== "Incident report" && !(Number.isInteger(input.days) && input.days >= 1 && input.days <= 180))
    errors.push("Days needed must be 1 to 180.");
  return errors;
}

export function isHighRisk(r: NewRequest): boolean {
  if (r.sensitivity === "Restricted") return true;
  return r.type === "Incident report" ? r.severity === "High" : r.days > 30;
}

export function ticketPayload(r: SecurityRequest): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    reference: r.id,
    summary: `${r.type}: ${r.system}`,
    priority: r.highRisk ? "P1" : "P3",
    sensitivity: r.sensitivity,
  };
  if (r.sensitivity === "Internal") payload.justification = r.justification;
  return payload;
}

export const dueHours = (r: NewRequest): number => (r.type === "Incident report" ? 4 : 24);

export function payloadNote(sensitivity: Sensitivity): string {
  return sensitivity === "Internal" ? "Justification sent." : `Justification held back: the data is ${sensitivity}.`;
}

export const step = (name: string, ok: boolean, detail: string): RunStep => ({ name, ok, detail });
