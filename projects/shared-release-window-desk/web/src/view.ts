import type { Change, Evidence, Space, Step } from "./types";

export function at(start: string, minutes: number): string {
  const [h, m] = start.split(":").map(Number);
  const total = (h * 60 + m + minutes) % 1440;
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

export type Line = { number: number; text: string; hit: boolean };

/** The lines around a piece of evidence, cut from the text it points at. */
export function excerpt(space: Space, evidence: Evidence, around = 2): Line[] {
  const text = evidence.source.startsWith("live:")
    ? space.clusters.find((c) => `live:${c.name}` === evidence.source)?.live
    : space.changes.find((c) => c.id === evidence.source)?.artefacts.find((a) => a.name === evidence.file)?.text;
  const lines = (text ?? "").split("\n");
  if (evidence.line < 1 || evidence.line > lines.length) return [];
  if (lines[evidence.line - 1].length > 200) return [{ number: evidence.line, text: evidence.text, hit: true }];
  const from = Math.max(1, evidence.line - around);
  const shown = lines.slice(from - 1, evidence.line + around).map((l) => l.trimEnd());
  const indent = Math.min(...shown.filter(Boolean).map((l) => l.length - l.trimStart().length), 99);
  return shown.map((l, i) => ({ number: from + i, text: l.slice(indent), hit: from + i === evidence.line }));
}

export function moved<T>(list: T[], index: number, by: number): T[] {
  const to = index + by;
  if (to < 0 || to >= list.length) return list;
  const out = [...list];
  [out[index], out[to]] = [out[to], out[index]];
  return out;
}

export function newChange(space: Space): Change {
  let n = 1;
  while (space.changes.some((c) => c.id === `NEW-${n}`)) n++;
  return {
    id: `NEW-${n}`, title: "New change", team: "", pipeline: "", run: "", cluster: space.clusters[0].name, priority: "should",
    minutes: 15, undo_minutes: 10, state: "", artefacts: [{ name: "pasted", text: "" }],
  };
}

export const breaks = (step: Step) => step.findings.filter((f) => f.level === "break");

export function verdict(space: Space, wrong: number): string {
  const n = space.changes.length;
  if (!n) return "The queue is empty.";
  const thing = space.changes.every((c) => c.pipeline) ? "green pipeline" : "change";
  const green = `${n} ${thing}${n === 1 ? "" : "s"}.`;
  if (!wrong) return `${green} In this order nothing goes wrong.`;
  return `${green} Run in this order, ${wrong} ${wrong === 1 ? "step goes" : "steps go"} wrong.`;
}
