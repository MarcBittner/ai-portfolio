import { Segment } from "./types";

const LINE = /^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s+(.+?)\s*$/;
const fmt = (h: number, m: number) => `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;

export function parseNote(note: string): { segments: Segment[]; errors: string[] } {
  const segments: Segment[] = [];
  const errors: string[] = [];
  note.split("\n").forEach((raw, i) => {
    if (!raw.trim()) return;
    const m = LINE.exec(raw);
    if (!m) { errors.push(`line ${i + 1}: expected "HH:MM-HH:MM what happened"`); return; }
    const [h1, m1, h2, m2] = [m[1], m[2], m[3], m[4]].map(Number);
    if (h1 > 23 || h2 > 23 || m1 > 59 || m2 > 59) { errors.push(`line ${i + 1}: not a valid time`); return; }
    const minutes = h2 * 60 + m2 - (h1 * 60 + m1);
    if (minutes <= 0) { errors.push(`line ${i + 1}: end time must be after start time`); return; }
    segments.push({ start: fmt(h1, m1), end: fmt(h2, m2), minutes, text: m[5] });
  });
  if (segments.length > 40) errors.push("at most 40 lines per note");
  return { segments, errors };
}
