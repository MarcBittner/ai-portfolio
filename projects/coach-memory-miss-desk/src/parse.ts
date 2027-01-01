export interface Said {
  saidOn: string;
  speaker: "member" | "coach";
  text: string;
}
export const MAX_TEXT = 20_000;
export const MAX_SENTENCES = 150;
const MAX_SENTENCE = 400;

export function isDate(d: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return false;
  const t = new Date(`${d}T00:00:00Z`);
  return !Number.isNaN(t.getTime()) && t.toISOString().startsWith(d);
}

/** Reads `2026-03-02 member: text` lines. One sentence becomes one line, because a label points at one statement. */
export function parseConversation(text: string): { lines: Said[]; errors: string[] } {
  const errors: string[] = [];
  const turns: Said[] = [];
  if (!text.trim()) return { lines: [], errors: ["The conversation is empty."] };
  if (text.length > MAX_TEXT) return { lines: [], errors: [`The conversation is longer than ${MAX_TEXT.toLocaleString("en-US")} characters.`] };
  text.split(/\r?\n/).forEach((raw, i) => {
    const line = raw.replaceAll("\0", "").trim();
    if (!line) return;
    const m = /^(\d{4}-\d{2}-\d{2})\s+(member|coach)\s*:\s*(.*)$/i.exec(line);
    if (m) {
      if (!isDate(m[1]!)) errors.push(`Line ${i + 1}: ${m[1]} is not a date in the calendar.`);
      turns.push({ saidOn: m[1]!, speaker: m[2]!.toLowerCase() as Said["speaker"], text: m[3]! });
    } else if (turns.length) turns.at(-1)!.text += ` ${line}`;
    else errors.push(`Line ${i + 1} must start with a date and who spoke, for example "2026-03-02 member: I quit my job."`);
  });
  const lines = turns.flatMap((t) =>
    t.text.split(/(?<=[.!?])\s+/).map((x) => x.trim()).filter(Boolean).map((sentence) => ({ ...t, text: sentence })));
  if (lines.length > MAX_SENTENCES) errors.push(`That is ${lines.length} sentences. The limit is ${MAX_SENTENCES}.`);
  if (lines.some((l) => l.text.length > MAX_SENTENCE)) errors.push(`One sentence is longer than ${MAX_SENTENCE} characters.`);
  if (!errors.length && !lines.some((l) => l.speaker === "member")) errors.push("There is no line from the member.");
  return { lines, errors: errors.slice(0, 5) };
}
