export interface Hole { x: number; y: number; dia: number; layer: string }
export interface Callout { key: CalloutKey; nominal: number; plus: number; minus: number }
export interface Drawing { rev: string; holes: Hole[]; callouts: Partial<Record<CalloutKey, Callout>> }

export const CALLOUTS = {
  TUBE_HOLE_DIA: "Tube hole diameter",
  PLATE_THICKNESS: "Tubesheet thickness",
  GROOVE_DEPTH: "Gasket groove depth",
  MIN_LIGAMENT: "Minimum ligament between holes",
} as const;
export type CalloutKey = keyof typeof CALLOUTS;

export class DrawingError extends Error {}

const CALLOUT = /^([A-Z_]+)\s+(\d+(?:\.\d+)?)(?:\s+\+(\d+(?:\.\d+)?)\/-(\d+(?:\.\d+)?))?$/;

/** ASCII DXF: alternating group-code and value lines. Reads CIRCLE (holes) and TEXT (callouts); other entities are skipped. */
export function parseDxf(text: string): Drawing {
  const lines = text.split(/\r?\n/).map((l) => l.trim());
  while (lines.length && lines[lines.length - 1] === "") lines.pop();
  if (lines.length % 2) throw new DrawingError("Not an ASCII DXF: group codes and values must come in pairs.");
  const entities: { type: string; f: Map<number, string> }[] = [];
  for (let i = 0; i < lines.length; i += 2) {
    const code = Number(lines[i]);
    const value = lines[i + 1]!;
    if (!Number.isInteger(code)) throw new DrawingError(`Line ${i + 1}: "${lines[i]!.slice(0, 20)}" is not a DXF group code.`);
    if (code === 0) entities.push({ type: value, f: new Map() });
    else entities.at(-1)?.f.set(code, value);
  }
  const drawing: Drawing = { rev: "", holes: [], callouts: {} };
  for (const e of entities) {
    if (e.type === "CIRCLE") {
      const [x, y, r] = [10, 20, 40].map((c) => Number(e.f.get(c)));
      if (![x, y, r].every(Number.isFinite) || r! <= 0) throw new DrawingError("A CIRCLE is missing its centre or radius.");
      const layer = e.f.get(8) ?? "0";
      if (layer !== "OUTLINE") drawing.holes.push({ x: x!, y: y!, dia: r! * 2, layer });
    } else if (e.type === "TEXT") {
      const t = e.f.get(1) ?? "";
      if (t.startsWith("REV ")) drawing.rev = t.slice(4);
      const m = CALLOUT.exec(t);
      if (m && m[1]! in CALLOUTS) {
        const key = m[1] as CalloutKey;
        drawing.callouts[key] = { key, nominal: Number(m[2]), plus: Number(m[3] ?? 0), minus: Number(m[4] ?? 0) };
      }
    }
  }
  if (!drawing.holes.length) throw new DrawingError("No holes (CIRCLE entities) found in the drawing.");
  if (drawing.holes.length > 2000) throw new DrawingError("More than 2000 holes: too large for this demo.");
  const missing = (Object.keys(CALLOUTS) as CalloutKey[]).filter((k) => !drawing.callouts[k]);
  if (missing.length) throw new DrawingError(`Missing callout text: ${missing.join(", ")}.`);
  return drawing;
}
