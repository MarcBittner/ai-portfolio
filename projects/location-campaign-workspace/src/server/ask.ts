import { z } from "zod";
import type { Answer, AudienceSpec } from "../shared/types.js";
import type { Db } from "./db.js";
import { audienceDevices } from "./visits.js";

interface PlaceName {
  id: string;
  name: string;
  brand: string;
  area: string;
}

export const specSchema = z.object({
  placeIds: z.array(z.string()).min(1).max(12),
  minVisits: z.number().int().min(1).max(30),
  excludeOwnVisitors: z.boolean(),
});

const VISIT = /\b(visit|visited|visits|visitors|went|go|goes|been|stopped)\b/;

const WORDS: Record<string, number> = { once: 1, twice: 2, "three times": 3, "four times": 4, "five times": 5 };

export function planWithRules(question: string, places: PlaceName[]): AudienceSpec | null {
  const q = question.toLowerCase();
  if (!VISIT.test(q)) return null;
  const chains = [...new Set(places.map((p) => p.name.split(",")[0].toLowerCase()))].filter((c) => q.includes(c));
  const areas = [...new Set(places.map((p) => p.area.toLowerCase()))].filter((a) => q.includes(a));
  const competitors = /competitor|rival/.test(q);
  if (!chains.length && !areas.length && !competitors) return null;
  const exclude = /\b(not|never|but not|haven't|without)\b/.test(q);
  const target = exclude ? q.split(/\b(?:but not|not|never|haven't|without)\b/)[0] : q;
  const named = chains.filter((c) => target.includes(c));
  const picked = places.filter(
    (p) =>
      (named.length ? named.includes(p.name.split(",")[0].toLowerCase()) : competitors ? p.brand === "competitor" : true) &&
      (!areas.length || areas.includes(p.area.toLowerCase())),
  );
  if (!picked.length) return null;
  const digits = /(\d+)\s*(?:\+|or more)?\s*times/.exec(q) ?? /at least (\d+)/.exec(q);
  const word = Object.keys(WORDS).find((w) => q.includes(w));
  const minVisits = Math.min(30, Math.max(1, digits ? Number(digits[1]) : word ? WORDS[word] : 1));
  return { placeIds: picked.map((p) => p.id), minVisits, excludeOwnVisitors: exclude };
}

async function planWithModel(question: string, places: PlaceName[], gateway: string): Promise<AudienceSpec | null> {
  const system =
    `Turn a marketer's question into JSON {"placeIds":[],"minVisits":1,"excludeOwnVisitors":false}. ` +
    `Places: ${JSON.stringify(places)}. "yours" is the marketer's own brand. ` +
    `Reply {} if the question is not about who visited these places. JSON only.`;
  const res = await fetch(`${gateway.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    signal: AbortSignal.timeout(12000),
    body: JSON.stringify({
      model: "auto",
      temperature: 0,
      messages: [
        { role: "system", content: system },
        { role: "user", content: question },
      ],
    }),
  });
  if (!res.ok) throw new Error(`gateway ${res.status}`);
  const body = (await res.json()) as { choices?: { message?: { content?: string } }[] };
  const text = body.choices?.[0]?.message?.content ?? "";
  const parsed = specSchema.safeParse(JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1)));
  const known = new Set(places.map((p) => p.id));
  return parsed.success && parsed.data.placeIds.every((id) => known.has(id)) ? parsed.data : null;
}

export async function ask(db: Db, question: string, gateway?: string): Promise<Answer> {
  const places = db.prepare("SELECT id, name, brand, area FROM places").all() as PlaceName[];
  let query = planWithRules(question, places);
  let plannedBy: Answer["plannedBy"] = "rules";
  // The model only gets visit questions whose places the rules could not name.
  if (!query && gateway && VISIT.test(question.toLowerCase())) {
    query = await planWithModel(question, places, gateway).catch(() => null);
    if (query) plannedBy = "model";
  }
  if (!query) {
    return {
      question,
      understood: false,
      plannedBy,
      query: null,
      devices: null,
      explanation: "This workspace can only answer who visited which places, and how often. No query was run.",
    };
  }
  const names = places.filter((p) => query.placeIds.includes(p.id)).map((p) => p.name);
  return {
    question,
    understood: true,
    plannedBy,
    query,
    devices: audienceDevices(db, query).length,
    explanation: `Devices with ${query.minVisits}+ visits across ${names.join("; ")}${
      query.excludeOwnVisitors ? ", and no visit to your own stores" : ""
    }.`,
  };
}
