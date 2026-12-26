import type { FeatureCollection, Point } from "geojson";
import type { Clause, Decision, Fact, Note, Reading, Work } from "./types";

export function bits(mask: string): Uint8Array {
  return Uint8Array.from(atob(mask), (c) => c.charCodeAt(0));
}

/** Where all the given masks overlap. A fact without an area, such as a marker number, does not narrow it. */
export function overlap(masks: (string | null)[]): Uint8Array | null {
  const parts = masks.filter((m): m is string => m !== null).map(bits);
  if (!parts.length) return null;
  return parts.reduce((a, b) => a.map((v, i) => v & b[i]));
}

export function has(area: Uint8Array, cell: number): boolean {
  return ((area[cell >> 3] >> (7 - (cell & 7))) & 1) === 1;
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
const metres = (m: number) => `${Math.round(m).toLocaleString("en-US")} m`;

export function factText(c: Fact): string {
  const from = c.anchor?.name ?? "";
  switch (c.kind) {
    case "phone": return `Within ${metres(c.metres!)} of the phone`;
    case "distance": return `${metres(c.metres!)}${c.way ? " along the river" : ""} from ${from}, give or take ${metres(c.allowed!)}`;
    case "direction": return `${cap(c.way!)} of ${from}`;
    case "road": return `On ${c.line}`;
    case "bank": return c.side === "left" || c.side === "right"
      ? `${cap(c.side)} bank of ${c.line}, looking downstream` : `${cap(c.side!)} side of ${c.line}`;
    case "near": return `Within ${metres(c.metres!)} of ${from}`;
    case "ordinal": return `${cap(c.word ?? "asset")} number ${c.n} going ${c.way} from ${from}`;
    case "marker": return c.ids?.length ? `Marker ${c.ids.join(", ")}` : "A marker that is not on this map";
    case "type": return `Is a ${c.word}`;
  }
}

/** Cuts a note into plain and quoted parts, so that the reader sees which words were used. */
export function marked(text: string, clauses: Pick<Clause, "quote">[]): { text: string; used: boolean }[] {
  const used = new Array<boolean>(text.length).fill(false);
  for (const c of clauses) {
    const at = c.quote ? text.indexOf(c.quote) : -1;
    if (at >= 0) used.fill(true, at, at + c.quote.length);
  }
  const out: { text: string; used: boolean }[] = [];
  for (let i = 0; i < text.length; i++) {
    const last = out[out.length - 1];
    if (last && last.used === used[i]) last.text += text[i];
    else out.push({ text: text[i], used: used[i] });
  }
  return out;
}

export function stateText(d: Decision | undefined): string {
  if (!d) return "Reading";
  if (d.state === "placed") return `Pin on ${d.asset}`;
  if (d.state === "ask") return "Question for the crew";
  if (d.state === "conflict") return "Facts clash";
  return "No pin";
}

export function slip(d: Decision, option: Decision["relax"][number]): string {
  const then = option.assets.length === 1 ? `pin ${option.assets[0]}` : `${option.assets.length} assets left`;
  const facts = option.clauses.map((k) => d.clauses[k]);
  if (facts.length === 1 && facts[0].kind === "phone") return `Crew was not next to it: ${then}`;
  const names = facts.map((f) => (f.kind === "phone" ? "the phone position" : `“${f.quote}”`)).join(" and ");
  return `${cap(names)} ${facts.length > 1 ? "were slips" : "was a slip"}: ${then}`;
}

export function decidedBy(d: Decision, work: Work): string {
  const aside = work.dropped.map((k) => d.clauses[k]).filter(Boolean)
    .map((f) => (f.kind === "phone" ? "phone position" : `“${f.quote}”`));
  const said = work.answers.filter((a) => a.value !== null).map((a) => a.value);
  const person = [aside.length ? `set aside ${aside.join(" and ")}` : "", said.length ? `answered ${said.join(", ")}` : ""];
  return person.some(Boolean) ? `Person: ${person.filter(Boolean).join(", ")}` : "Facts agree";
}

export type Done = { note: Note; reading: Reading; decision: Decision; work: Work };

export function records(done: Done[], map: FeatureCollection): FeatureCollection {
  return {
    type: "FeatureCollection",
    features: done.filter((d) => d.decision.asset).map(({ note, reading, decision, work }) => {
      const asset = map.features.find((f) => String(f.properties?.id) === decision.asset)!;
      return {
        type: "Feature", geometry: asset.geometry as Point,
        properties: {
          asset: decision.asset, kind: asset.properties?.kind, problem: reading.status, note: note.text,
          decided_by: decidedBy(decision, work), read_by: reading.label,
        },
      };
    }),
  };
}

export function report(done: Done[]): string {
  const set = done.filter((d) => d.decision.asset);
  const open = done.filter((d) => !d.decision.asset);
  const lines = [`${set.length} of ${done.length} crew notes have a pin.`];
  for (const d of set) lines.push(`- ${d.decision.asset}: ${d.reading.status}. ${decidedBy(d.decision, d.work)}.`);
  if (open.length) lines.push("Still open:");
  for (const d of open) {
    const ask = d.decision.relax[0]?.ask ?? d.decision.question?.text;
    lines.push(`- “${d.note.text}” ${ask ? `Ask: ${ask}` : d.decision.reason}`);
  }
  return lines.join("\n");
}
