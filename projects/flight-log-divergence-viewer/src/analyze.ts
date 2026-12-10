import type { Command, Log, Telemetry } from "./log";

export type Axis = "alt" | "speed" | "heading";
export const AXES: Record<Axis, { label: string; unit: string; rate: number; tolerance: number; command: Command["name"] }> = {
  alt: { label: "Altitude", unit: "m", rate: 2.5, tolerance: 15, command: "SET_ALT" },
  speed: { label: "Airspeed", unit: "m/s", rate: 0.5, tolerance: 2.5, command: "SET_SPEED" },
  heading: { label: "Heading", unit: "deg", rate: 3, tolerance: 12, command: "SET_HEADING" },
};
const AXIS_KEYS = Object.keys(AXES) as Axis[];

export const COMMAND_DELAY = 2;
export const ACK_TIMEOUT = 5;
export const LOOKBACK = 60;

export type Detector = "single-sample" | "sustained";
export const DETECTORS: Record<Detector, { holdSeconds: number; note: string }> = {
  "single-sample": { holdSeconds: 0, note: "flags any one sample outside tolerance" },
  sustained: { holdSeconds: 5, note: "flags only a departure that lasts 5 seconds" },
};

export const wrap = (d: number) => ((((d + 180) % 360) + 360) % 360) - 180;

export function slew(from: number, to: number, step: number, circular: boolean): number {
  const gap = circular ? wrap(to - from) : to - from;
  const next = from + Math.max(-step, Math.min(step, gap));
  return circular ? (next + 360) % 360 : next;
}

/** What the aircraft should be doing at each sample, given only the commands the operator sent. */
export function expectedTrack(log: Log): Record<Axis, number[]> {
  const out: Record<Axis, number[]> = { alt: [], speed: [], heading: [] };
  const first = log.telemetry[0];
  if (!first) return out;
  for (const axis of AXIS_KEYS) {
    const commands = log.commands.filter((c) => c.name === AXES[axis].command);
    let value = first[axis], target = first[axis], next = 0, prevT = first.t;
    for (const sample of log.telemetry) {
      while (next < commands.length && commands[next].t + COMMAND_DELAY <= sample.t) target = commands[next++].value;
      value = slew(value, target, AXES[axis].rate * (sample.t - prevT), axis === "heading");
      prevT = sample.t;
      out[axis].push(value);
    }
  }
  return out;
}

export interface Divergence { axis: Axis; t: number; expected: number; actual: number; error: number }

const errorAt = (axis: Axis, s: Telemetry, expected: number) => (axis === "heading" ? wrap(s[axis] - expected) : s[axis] - expected);

export function divergences(log: Log, expected: Record<Axis, number[]>, detector: Detector): Divergence[] {
  const hold = DETECTORS[detector].holdSeconds;
  const found: Divergence[] = [];
  for (const axis of AXIS_KEYS) {
    let start = -1;
    for (let i = 0; i < log.telemetry.length; i++) {
      const s = log.telemetry[i];
      if (Math.abs(errorAt(axis, s, expected[axis][i])) <= AXES[axis].tolerance) {
        start = -1;
        continue;
      }
      if (start < 0) start = i;
      if (s.t - log.telemetry[start].t >= hold) {
        const first = log.telemetry[start];
        found.push({ axis, t: first.t, expected: round(expected[axis][start]), actual: round(first[axis]), error: round(errorAt(axis, first, expected[axis][start])) });
        break;
      }
    }
  }
  return found.sort((a, b) => a.t - b.t);
}

const round = (v: number) => Math.round(v * 10) / 10;
export const clock = (t: number) => `T+${String(Math.floor(t / 60)).padStart(2, "0")}:${String(Math.floor(t % 60)).padStart(2, "0")}`;

export interface TimelineEvent { id: string; t: number; type: "command" | "fault" | "no-ack" | "divergence"; text: string }

export function analyze(log: Log, detector: Detector = "sustained") {
  const expected = expectedTrack(log);
  const found = divergences(log, expected, detector);
  const end = log.telemetry.at(-1)?.t ?? 0;
  const events: TimelineEvent[] = [];
  for (const c of log.commands) {
    events.push({ id: c.id, t: c.t, type: "command", text: `Operator sent ${c.name} ${c.value}` });
    const ack = log.acks.find((a) => a.of === c.id && a.t >= c.t && a.t - c.t <= ACK_TIMEOUT);
    if (!ack && c.t + ACK_TIMEOUT <= end) events.push({ id: `N-${c.id}`, t: c.t + ACK_TIMEOUT, type: "no-ack", text: `No acknowledgement for ${c.name} within ${ACK_TIMEOUT} s` });
  }
  for (const f of log.faults) events.push({ id: f.id, t: f.t, type: "fault", text: `${f.code}: ${f.text}` });
  const first = found[0];
  if (first) {
    const a = AXES[first.axis];
    events.push({ id: "D1", t: first.t, type: "divergence", text: `${a.label} left tolerance: expected ${first.expected} ${a.unit}, actual ${first.actual} ${a.unit}` });
  }
  events.sort((x, y) => x.t - y.t);
  const before = first ? events.filter((e) => e.type !== "divergence" && e.t <= first.t && e.t >= first.t - LOOKBACK) : [];
  const summary = !log.telemetry.length
    ? "No telemetry in this log, so there is nothing to compare."
    : !first
      ? "No divergence: altitude, airspeed and heading stayed within tolerance of what was commanded."
      : `First divergence at ${clock(first.t)}: ${AXES[first.axis].label.toLowerCase()} was ${Math.abs(first.error)} ${AXES[first.axis].unit} off what was commanded. ` +
        (before.length ? `In the ${LOOKBACK} s before: ${before.map((e) => `${e.text} at ${clock(e.t)} [${e.id}]`).join("; ")}.` : `No command or fault was logged in the ${LOOKBACK} s before it.`);
  return { expected, divergences: found, first: first ?? null, events, before, summary };
}
