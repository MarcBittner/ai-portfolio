import { readSheet } from "read-excel-file/browser";
import writeExcelFile from "write-excel-file/browser";
import type { Plan, Table } from "./engine/types";

const two = (n: number) => String(n).padStart(2, "0");
const asText = (c: unknown): string =>
  c === null || c === undefined ? "" : c instanceof Date
    ? `${c.getUTCFullYear()}-${two(c.getUTCMonth() + 1)}-${two(c.getUTCDate())} ${two(c.getUTCHours())}:${two(c.getUTCMinutes())}`
    : String(c);

/** Reads a chosen file in the browser. It is not sent anywhere. */
export async function readChosen(f: File): Promise<Table | string> {
  if (f.size > 5_000_000) throw new Error("This file is over 5 MB. Export only the attendee columns.");
  const head = new Uint8Array(await f.slice(0, 4).arrayBuffer());
  if (head[0] === 0x50 && head[1] === 0x4b) {
    try {
      return (await readSheet(f)).map((r) => r.map(asText));
    } catch {
      throw new Error("This workbook cannot be read. It may be protected. Save it again as .xlsx or .csv.");
    }
  }
  if (head[0] === 0xd0 && head[1] === 0xcf) throw new Error("This is an old .xls or a password-protected workbook. Save it as .xlsx without a password.");
  const bytes = await f.arrayBuffer();
  let text: string;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    text = new TextDecoder("windows-1252").decode(bytes);
  }
  if (/[\0\x01-\x08]/.test(text.slice(0, 2000))) throw new Error("This is not a spreadsheet or a CSV file.");
  return text;
}

export function runSheets(plan: Plan): { sheet: string; rows: Table }[] {
  const by = (...a: string[]) => plan.people.filter((p) => a.includes(p.action)).sort((x, y) => x.name.localeCompare(y.name));
  const r = plan.accounts.registration, t = plan.accounts.printed;
  return [
    { sheet: "Print", rows: [["Name", "Title", "Company", "Badge Type", "Confirmation #", "New or reprint", "Why"],
      ...by("new", "reprint").map((p) => [p.next!.name, p.next!.title, p.next!.company, p.next!.type, p.conf, p.action === "new" ? "New" : "Reprint", p.reasons.join(". ")])] },
    { sheet: "Take off the table", rows: [["Badge No.", "Name on badge", "Company", "Why"],
      ...by("pull", "reprint", "leave").flatMap((p) => p.pull.map((b) => [b.no, b.name, b.company, p.action === "reprint" ? "Replaced by a reprint" : p.reasons.join(". ")]))] },
    { sheet: "Hold at the desk", rows: [["Question", "Ask the client"], ...plan.questions.map((q) => [q.title, q.toClient])] },
    { sheet: "Desk list", rows: [["Name", "Title", "Company", "Badge Type", "Confirmation #", "Note"],
      ...by("new", "reprint", "leave").map((p) => [p.next!.name, p.next!.title, p.next!.company, p.next!.type, p.conf, p.reasons.filter((x) => x.startsWith("Namesake")).join(". ")])] },
    { sheet: "Row check", rows: [["Registration export", "Rows"], ["One badge each", `${r.badge}`], ["Second row of the same person", `${r.merged}`], ["Cancelled or not coming", `${r.cancelled}`],
      ["Waitlisted", `${r.waitlisted}`], ["Waiting for an answer", `${r.ask}`], ["No name, not read", `${r.unreadable}`], ["", ""], ["Print file", "Badges"], ["Right as printed", `${t.leave}`],
      ["Replaced by a reprint", `${t.reprint}`], ["Pulled", `${t.pull}`], ["Waiting for an answer", `${t.ask}`], ["No name, not read", `${t.unreadable}`]] },
  ];
}

export async function saveWorkbook(name: string, sheets: { sheet: string; rows: Table }[]): Promise<void> {
  await writeExcelFile(
    sheets.map(({ sheet, rows }) => ({
      sheet,
      stickyRowsCount: 1,
      columns: (rows[0] ?? []).map((_, i) => ({ width: Math.min(60, Math.max(10, ...rows.map((r) => (r[i] ?? "").length + 2))) })),
      data: rows.map((r, n) => r.map((c) => (sheet === "Row check" && /^\d+$/.test(c) ? { value: Number(c), type: Number } : { value: c, type: String, fontWeight: n === 0 ? ("bold" as const) : undefined }))),
    })),
  ).toFile(name);
}
