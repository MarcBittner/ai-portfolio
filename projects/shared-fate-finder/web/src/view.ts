import type { Box, Cell, Cost, Finding, Move, State } from "./types";

export type Tone = "good" | "warn" | "bad" | "none";

export const tone = (share: number | null | undefined): Tone =>
  share == null ? "none" : share >= 0.95 ? "good" : share >= 0.5 ? "warn" : "bad";
export const mark: Record<Tone, string> = { good: "✓", warn: "!", bad: "✕", none: "" };

/** Never rounds a loss away: 99.6 % is shown as 99 %, and only a full count is 100 %. */
export const percent = (share: number | null | undefined) =>
  share == null ? "–" : `${share > 0 && share < 0.01 ? "<1" : Math.floor(share * 100 + 1e-9)}%`;

/** The code said one thing and the requests said another, by at least 25 points. */
export function disagreement(box: Box | undefined, cell: Cell | undefined, cut: boolean): string | null {
  if (box?.share == null || !cell) return null;
  const predicted = 1 - (cut ? cell.stays : cell.lost);
  if (Math.abs(predicted - box.share) < 0.25) return null;
  return predicted > box.share ? "worse than the code predicts" : "better than the code predicts";
}

/** After the cut only what stays shared can cross from one slice to another. */
export const crosses = (slices: string[][], a: string, b: string) =>
  slices.length > 1 && !slices.some((s) => s.includes(a) && s.includes(b));

export function statusLine(state: State, me = ""): string {
  if (state.status !== "ready") return "The lab is starting. This takes a few seconds.";
  if (state.task) {
    const { by, what, step, left } = state.task;
    return `${by === me ? "You run" : `${by} runs`} “${what}”, about ${left} s to go.${step ? ` ${step}.` : ""}`.replace("?.", "?");
  }
  return "The lab is free. All six parts answered at the last check.";
}

type Next = { text: string; tab?: "plan" | "stays"; press?: string };

/** One line above the grid, so that nobody has to guess what to do. */
export function nextStep(state: State): Next | null {
  if (state.status !== "ready" || state.task) return null;
  const { one, slices } = state.grids;
  if (state.layout === "one") {
    return one.claims
      ? { text: "Next, split the service into slices and break claims again.", tab: "plan", press: "Open the slice plan" }
      : { text: "Press Break claims. The Claims row fills from real requests in about 20 seconds." };
  }
  if (slices.claims && state.migrations?.without) return null;
  return slices.claims
    ? { text: "The cut does not protect the database that all slices share.", tab: "stays", press: "See what it does not fix" }
    : { text: "The service is cut into slices. Press Break claims to see who suffers now, or Reset sample data to start from one service." };
}

export function moveLine(move: Move): string {
  if (move.refused) return move.refused;
  const late = move.late ? ` ${move.late} took longer than a second.` : "";
  return `of ${move.sent} requests failed while the paths moved, in ${move.seconds} s.${late} There were never more than ${move.most_processes} processes.`;
}

export function costLine(one: Cost, slices: Cost, name: string): string {
  const [a, b] = [one.boxes[one.area].p99, slices.boxes[slices.area].p99];
  if (a == null || b == null) return "";
  const change = b / a;
  const rounded = `${Math.round(a)} ms before and ${Math.round(b)} ms after`;
  if (change > 1.15) return `The slowest 1% of ${name} got slower with the cut: ${rounded}. The slice has ${slices.processes} process${slices.processes > 1 ? "es" : ""} to do the work of ${one.processes}.`;
  if (change < 0.87) return `The slowest 1% of ${name} got faster with the cut this time: ${rounded}.`;
  return `The slowest 1% of ${name} took about as long: ${rounded}. This rush was not big enough to show a difference.`;
}

const FIRST: Record<string, string> = {
  claims: "blocks-loop", notes: "thread-wait", payouts: "holds-connection", appointments: "lock-no-limit", signin: "shared-host",
};
export const findingFor = (findings: Finding[], area: string) =>
  findings.find((f) => f.rule === FIRST[area] && (f.area === area || f.areas.includes(area)));

export const clock = (iso: string, now = new Date()) => {
  const at = new Date(iso);
  const time = at.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  return at.toDateString() === now.toDateString() ? time : `${at.toLocaleDateString()} ${time}`;
};

export function dedent(lines: string[]): string[] {
  const indents = lines.filter((l) => l.trim()).map((l) => l.length - l.trimStart().length);
  const shared = indents.length ? Math.min(...indents) : 0;
  return lines.map((l) => l.slice(shared));
}
