import type { Call, LadderRow, Status } from "./types";

export const STATUS: Record<Status, string> = { proven: "Proven", likely: "Likely, not proven", open: "Open", clean: "No fault" };

export interface Group { key: string; rows: LadderRow[]; first: LadderRow }

/** Resends of one message become one line, so eleven copies of an answer do not hide the rest. */
export function group(rows: LadderRow[]): Group[] {
  const count = new Map<string, LadderRow[]>();
  const keyOf = (r: LadderRow) => [r.leg, r.in, r.outside, r.sbc, r.label, r.answer, /^cseq:.*$/im.exec(r.raw)?.[0]].join("|");
  for (const r of rows) count.set(keyOf(r), [...(count.get(keyOf(r)) ?? []), r]);
  const out: Group[] = [];
  const done = new Set<string>();
  for (const r of rows) {
    const key = keyOf(r);
    const all = count.get(key)!;
    if (all.length < 3) out.push({ key: r.id, rows: [r], first: r });
    else if (!done.has(key)) {
      done.add(key);
      out.push({ key: r.id, rows: all, first: r });
    }
  }
  return out;
}

export interface Arrow { from: number; to: number; stopped: boolean; known: boolean }

/** Lanes: 0 carrier, 1 firewall, 2 SBC, 3 Amazon Connect. A message that one point saw and the other did not stops at the firewall. */
export function arrow(r: LadderRow, seen: Call["seen"]): Arrow {
  if (r.leg === "connect") return { from: r.in ? 3 : 2, to: r.in ? 2 : 3, stopped: false, known: true };
  const both = seen.outside && seen.sbc;
  const start = r.in ? 0 : 2;
  const end = r.in ? 2 : 0;
  const passed = r.in ? r.sbc : r.outside;
  const left = r.in ? r.outside : r.sbc;
  if (both) return left && !passed ? { from: start, to: 1, stopped: true, known: true } : { from: start, to: end, stopped: false, known: true };
  // One capture: the far half of the path is not in the files.
  if (seen.sbc) return { from: r.in ? 1 : 2, to: r.in ? 2 : 1, stopped: false, known: false };
  return { from: r.in ? 0 : 1, to: r.in ? 1 : 0, stopped: false, known: false };
}

/** Which captures can speak about this line. A capture filtered to SIP knows nothing of the audio. */
export function seenBy(call: Pick<Call, "seen" | "audio">, r: LadderRow): Call["seen"] {
  if (r.leg !== "audio") return call.seen;
  const points = call.audio[r.in ? "in" : "out"];
  return { outside: !!points.outside, sbc: !!points.sbc };
}

export function clock(seconds: number): string {
  if (seconds < 100) return `${seconds.toFixed(1)} s`;
  const whole = Math.floor(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/** The lines of a SIP message, with the ones that the verdict speaks of marked. */
export function lines(raw: string, header: string): { text: string; hit: boolean }[] {
  const start = header.toLowerCase();
  return raw.replace(/\r/g, "").trimEnd().split("\n").map((text) => ({
    text, hit: !!start && (text.toLowerCase().startsWith(start + ":") || (start.endsWith("=") && text.toLowerCase().startsWith(start))),
  }));
}
