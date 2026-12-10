import { garment } from "./data";
import { parseWithRules } from "./rules";
import { AREAS, DIRECTIONS, type Area, type Direction, type Note, type Signal } from "./types";

export type Reading = { signals: Signal[]; source: string; rejected: string[] };

const SYSTEM =
  "You read clothing fit feedback. Reply with JSON only, one entry per fit problem or compliment, like this: " +
  '{"signals":[{"area":"waist","direction":"too_tight","strong":false,"evidence":"waist felt tight"}]}. ' +
  "area is one of: inseam, sleeve, length, waist, shoulder. direction is one of: too_long, too_short, too_tight, too_loose, good. " +
  "evidence is 2 to 5 words copied letter for letter from the note. inseam is pant leg length; length is dress length.";

const WIDTH: Area[] = ["waist", "shoulder"];

/** Code validates every model claim: known values, a quote that is really in the note, and an area the garment has. */
export function validate(raw: string, note: Note): { signals: Signal[]; rejected: string[] } {
  const signals: Signal[] = [];
  const rejected: string[] = [];
  // Small models often break the outer brackets, so each flat signal object is read on its own.
  const list = (raw.match(/\{[^{}]*"area"[^{}]*\}/g) ?? []).flatMap((x) => {
    try {
      return [JSON.parse(x)];
    } catch {
      return [];
    }
  });
  if (!list.length) return { signals, rejected: ["model reply had no readable signals"] };
  const item = garment(note.itemId);
  for (const s of list.slice(0, 8)) {
    const area = s?.area as Area;
    const direction = s?.direction as Direction;
    const evidence = String(s?.evidence ?? "").trim();
    if (!AREAS.includes(area) || !DIRECTIONS.includes(direction)) rejected.push("unknown area or direction");
    else if (!evidence || !note.text.toLowerCase().includes(evidence.toLowerCase())) rejected.push(`${area}: quote is not in her note`);
    else if (item?.fit[area] === undefined) rejected.push(`${area}: this garment has no ${area}`);
    else if (direction !== "good" && WIDTH.includes(area) !== (direction === "too_tight" || direction === "too_loose"))
      rejected.push(`${area}: cannot be ${direction.replace("_", " ")}`);
    else if (!signals.some((x) => x.area === area))
      signals.push({ itemId: note.itemId, area, direction, strong: s.strong === true, evidence });
  }
  return { signals, rejected };
}

export async function readNote(note: Note, useModel: boolean, visitor: string): Promise<Reading> {
  const rules = () => parseWithRules(note);
  const base = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!useModel) return { signals: rules(), source: "built-in rules (model switched off)", rejected: [] };
  if (!base) return { signals: rules(), source: "built-in rules (no model configured)", rejected: [] };
  try {
    const res = await fetch(`${base}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [
          { role: "system", content: SYSTEM },
          { role: "user", content: `Garment: ${garment(note.itemId)?.name}\nNote: ${note.text}` },
        ],
        max_tokens: 220,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 25000)),
    });
    if (res.status === 429) return { signals: rules(), source: "built-in rules (free model limit reached)", rejected: [] };
    if (!res.ok) throw new Error(String(res.status));
    const d = await res.json();
    if (d.x_tier === "offline") return { signals: rules(), source: "built-in rules (no model answered)", rejected: [] };
    const { signals, rejected } = validate(d.choices[0].message.content, note);
    if (!signals.length) return { signals: rules(), source: "built-in rules (model reply failed the checks)", rejected };
    const label = d.x_label || (d.x_tier === "fallback" ? "small fallback model" : "free hosted model");
    const missed = rules().filter((r) => !signals.some((x) => x.area === r.area));
    const source = missed.length ? `${label}; built-in rules added ${missed.length} it missed` : label;
    return { signals: [...signals, ...missed], source, rejected };
  } catch {
    return { signals: rules(), source: "built-in rules (no model answered)", rejected: [] };
  }
}
