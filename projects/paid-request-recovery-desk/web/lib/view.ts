import type { Item, Report, Row } from "./types";

export const COLUMNS: Record<string, string[]> = {
  accounts: ["account_id", "name"],
  requests: ["request_id", "submitted_at", "form", "form_version", "account_id", "contact_email", "service", "source_lang", "target_lang", "file_mb", "needed_by", "quote"],
  deals: ["deal_id", "request_id", "account_id", "created_at", "amount"],
  payments: ["payment_id", "deal_id", "amount", "status", "paid_at"],
  projects: ["project_id", "external_ref", "account_id", "service", "source_lang", "target_lang", "created_at", "created_by", "status"],
  invoices: ["invoice_id", "project_id", "amount", "created_at"],
  emails: ["email_id", "deal_id", "to_email", "status", "sent_at"],
};

export function toCsv(table: string, rows: Row[]): string {
  const cell = (v: string) => (/[",\n\r]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v);
  return [COLUMNS[table].join(","), ...rows.map((r) => COLUMNS[table].map((c) => cell(r[c] ?? "")).join(","))].join("\n");
}

export const dollars = (amount: string) => {
  const [whole, part] = amount.split(".");
  return `$${whole.replace(/\B(?=(\d{3})+$)/g, ",")}.${part}`;
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function when(time: string, asOf: string): string {
  const [day, clock] = time.split(" ");
  if (day === asOf.slice(0, 10)) return `today ${clock}`;
  const [, month, date] = day.split("-").map(Number);
  return `${date} ${MONTHS[month - 1]} ${clock}`;
}

export function nextDeadline(items: Item[]): Item | undefined {
  return items
    .filter((i) => !i.date_passed && i.breaks.some((b) => b.kind === "no_project" || b.kind === "no_answer"))
    .sort((a, b) => a.needed_by.localeCompare(b.needed_by))[0];
}

export function headline(report: Report): string {
  const { paid_no_project: lost, broken, requests } = report.summary;
  if (lost) return `${lost} ${lost === 1 ? "client request is" : "client requests are"} paid and ${lost === 1 ? "has" : "have"} no project.`;
  const loose = report.unplaced_payments.length;
  if (loose) return `${loose} ${loose === 1 ? "payment belongs" : "payments belong"} to no request.`;
  if (!requests) return "No requests loaded yet.";
  if (broken) return `No paid request is known to lack a project. ${broken} still ${broken === 1 ? "needs" : "need"} work.`;
  return "Every request is where it should be.";
}
