export const CHANNELS = ["alt", "speed", "heading", "motorTemp", "rssi"] as const;
export type Channel = (typeof CHANNELS)[number];

export type Telemetry = { t: number; kind: "telemetry" } & Record<Channel, number>;
export type Command = { t: number; kind: "command"; id: string; name: "SET_ALT" | "SET_SPEED" | "SET_HEADING"; value: number };
export type Ack = { t: number; kind: "ack"; id: string; of: string };
export type Fault = { t: number; kind: "fault"; id: string; code: string; text: string };
export type Entry = Telemetry | Command | Ack | Fault;

export interface Log { telemetry: Telemetry[]; commands: Command[]; acks: Ack[]; faults: Fault[]; problems: string[] }

const COMMANDS = ["SET_ALT", "SET_SPEED", "SET_HEADING"];
export const MAX_LINES = 5000;

const num = (v: unknown) => typeof v === "number" && Number.isFinite(v);
const text = (v: unknown) => typeof v === "string" && v.length > 0 && v.length <= 160;

function check(e: Record<string, unknown>): string | undefined {
  if (!num(e.t) || (e.t as number) < 0) return "t must be a number of seconds";
  if (e.kind === "telemetry") {
    const missing = CHANNELS.filter((c) => !num(e[c]));
    return missing.length ? `telemetry is missing ${missing.join(", ")}` : undefined;
  }
  if (!text(e.id)) return "id is required";
  if (e.kind === "command") return COMMANDS.includes(e.name as string) && num(e.value) ? undefined : "unknown command or bad value";
  if (e.kind === "ack") return text(e.of) ? undefined : "ack needs 'of'";
  if (e.kind === "fault") return text(e.code) && text(e.text) ? undefined : "fault needs code and text";
  return "unknown kind";
}

/** One JSON object per line. Bad lines are reported and skipped, never silently dropped. */
export function parseLog(source: string): Log {
  const log: Log = { telemetry: [], commands: [], acks: [], faults: [], problems: [] };
  const lines = source.split("\n");
  if (lines.length > MAX_LINES) log.problems.push(`Only the first ${MAX_LINES} lines were read.`);
  let last = -Infinity, unordered = 0;
  lines.slice(0, MAX_LINES).forEach((line, i) => {
    if (!line.trim()) return;
    let e: Record<string, unknown>;
    try {
      e = JSON.parse(line);
    } catch {
      log.problems.push(`Line ${i + 1}: not valid JSON`);
      return;
    }
    const problem = e && typeof e === "object" ? check(e) : "not an object";
    if (problem) {
      log.problems.push(`Line ${i + 1}: ${problem}`);
      return;
    }
    const entry = e as unknown as Entry;
    if (entry.t < last) unordered++;
    else last = entry.t;
    if (entry.kind === "telemetry") log.telemetry.push(entry);
    else if (entry.kind === "command") log.commands.push(entry);
    else if (entry.kind === "ack") log.acks.push(entry);
    else log.faults.push(entry);
  });
  if (unordered) log.problems.push(`${unordered} line(s) arrived out of time order and were re-sorted.`);
  for (const list of [log.telemetry, log.commands, log.acks, log.faults]) list.sort((a, b) => a.t - b.t);
  return log;
}
