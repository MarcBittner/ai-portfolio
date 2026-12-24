import type { Read, Stakes, Stream } from "./types";

const STREAM_COLUMNS = ["partner", "letter", "language", "stakes", "letters_per_week", "read_minutes", "hand_minutes", "fixed_percent", "template_hours", "version", "sent_unread"];
const READ_COLUMNS = ["partner", "letter", "language", "date", "version", "qualified", "letters_read", "serious_errors", "reviewer", "note"];
const OPTIONAL = ["fixed_percent", "template_hours", "sent_unread", "reviewer", "note"];
export const MAX_STREAMS = 200;
export const MAX_READS = 5000;

const idOf = (r: Record<string, string>) => `${r.partner} / ${r.letter} / ${r.language}`;
const cell = (v: string | number) => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
const table = (head: string[], rows: (string | number)[][]) => [head, ...rows].map((r) => r.map(cell).join(",")).join("\n");

export const streamsCsv = (streams: Stream[]): string =>
  table(STREAM_COLUMNS, streams.map((s) => [s.partner, s.letter, s.language, s.stakes, s.volume, s.readMin, s.handMin, s.fixed, s.templateHours, s.version, s.unread]));
export const readsCsv = (reads: Read[]): string =>
  table(READ_COLUMNS, reads.map((r) => [...r.stream.split(" / "), r.date, r.version, r.qualified ? "yes" : "no", r.letters, r.serious, r.reviewer, r.note]));

function cells(text: string): { line: number; cells: string[] }[] {
  const first = text.slice(0, text.search(/\n|$/));
  const mark = ["\t", ";", ","].find((c) => first.includes(c)) ?? ",";
  const rows: { line: number; cells: string[] }[] = [];
  let [line, begin, value, quoted] = [1, 1, "", false];
  let row: string[] = [];
  const close = () => { row.push(value.trim()); if (row.some(Boolean)) rows.push({ line: begin, cells: row }); row = []; value = ""; };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c !== '"') value += c;
      else if (text[i + 1] === '"') { value += c; i++; } else quoted = false;
    } else if (c === '"' && !value.trim()) { quoted = true; value = ""; }
    else if (c === mark) { row.push(value.trim()); value = ""; }
    else if (c === "\n") { close(); begin = line; }
    else if (c !== "\r") value += c;
  }
  close();
  return rows;
}

function records(name: string, text: string, columns: string[], errors: string[]) {
  const [head, ...rows] = cells(text.replace(/^\uFEFF/, "").trim());
  const names = head?.cells.map((c) => c.toLowerCase().replace(/\s+/g, "_")) ?? [];
  const missing = columns.find((c) => !OPTIONAL.includes(c) && !names.includes(c));
  if (missing) { errors.push(`${name}: the column ${missing} is missing. The first line must name the columns.`); return []; }
  return rows.map((r) => ({ line: r.line, r: Object.fromEntries(columns.map((c) => [c, r.cells[names.indexOf(c)] ?? ""])) as Record<string, string> }));
}

export function parseTables(streamText: string, readText: string): { streams: Stream[]; reads: Read[]; errors: string[] } {
  const errors: string[] = [];
  const streams: Stream[] = [];
  const reads: Read[] = [];
  if (!streamText.trim()) return { streams, reads, errors: ["Letters: paste a table or open a file."] };
  let where = "";
  const say = (m: string) => { errors.push(`${where}: ${m}.`); return NaN; };
  const number = (r: Record<string, string>, key: string, low: number, high: number, whole = true) => {
    const v = r[key] === "" && OPTIONAL.includes(key) ? 0 : /^\d{1,7}(\.\d{1,3})?$/.test(r[key]) ? +r[key] : NaN;
    return v >= low && v <= high && (!whole || Number.isInteger(v)) ? v
      : say(`${key} must be a ${whole ? "" : "decimal "}number from ${low} to ${high.toLocaleString("en-US")}`);
  };
  const names = (r: Record<string, string>) => {
    for (const key of ["partner", "letter", "language", "version"]) {
      r[key] = r[key].replace(/\s+/g, " ").replace(/ \/ /g, "/");
      if (!r[key] || r[key].length > 60) say(`${key} must have 1 to 60 characters`);
    }
  };
  const seen = new Set<string>();
  for (const { line, r } of records("Letters", streamText, STREAM_COLUMNS, errors)) {
    where = `Letters, line ${line}`;
    names(r);
    const stakes = r.stakes.toLowerCase() as Stakes;
    if (!["rights", "action", "information"].includes(stakes)) say("stakes must be rights, action or information");
    if (seen.has(idOf(r).toLowerCase())) say("this letter is listed twice");
    seen.add(idOf(r).toLowerCase());
    streams.push({
      id: idOf(r), partner: r.partner, letter: r.letter, language: r.language, stakes, volume: number(r, "letters_per_week", 1, 1_000_000),
      readMin: number(r, "read_minutes", 0.1, 600, false), handMin: number(r, "hand_minutes", 0.1, 600, false),
      fixed: number(r, "fixed_percent", 0, 100), templateHours: number(r, "template_hours", 0, 1000, false), version: r.version, unread: number(r, "sent_unread", 0, 1_000_000),
    });
  }
  const byId = new Map(streams.map((s) => [s.id.toLowerCase(), s.id]));
  // With the first table broken, each read would only repeat its fault.
  if (readText.trim() && !errors.length) {
    for (const { line, r } of records("Reads", readText, READ_COLUMNS, errors)) {
      where = `Reads, line ${line}`;
      names(r);
      const stream = byId.get(idOf(r).toLowerCase());
      if (!stream) say("there is no such letter in the first table");
      if (!/^\d{4}-\d{2}-\d{2}$/.test(r.date) || Number.isNaN(Date.parse(r.date))) say("date must look like 2027-02-01");
      const q = r.qualified.toLowerCase();
      if (!["yes", "no", "y", "n", "true", "false"].includes(q)) say("qualified must be yes or no");
      const letters = number(r, "letters_read", 1, 1_000_000);
      const serious = number(r, "serious_errors", 0, 1_000_000);
      if (serious > letters) say("more serious errors than letters");
      reads.push({ stream: stream ?? "", date: r.date, version: r.version, reviewer: r.reviewer.slice(0, 60), qualified: "yt".includes(q[0]), letters, serious, note: r.note.slice(0, 200) });
    }
  }
  if (!errors.length && !streams.length) errors.push("Letters: the table has no lines below its header.");
  if (streams.length > MAX_STREAMS) errors.push(`Letters: at most ${MAX_STREAMS} lines.`);
  if (reads.length > MAX_READS) errors.push(`Reads: at most ${MAX_READS.toLocaleString("en-US")} lines.`);
  return { streams, reads, errors };
}
