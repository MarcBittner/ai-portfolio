import { chat, extractJson } from "./llm";
import { q } from "./db";
import { inches } from "./queries";

export const CITE_FIELDS = ["first", "last", "sport", "position", "class", "home_town", "height", "previous_school"] as const;

export interface Suggestion {
  verdict: "merge" | "no_merge" | "unsure";
  candidate_id: string | null;
  fields: string[];
  reason: string;
  tier: "model" | "rules";
  tierNote: string;
}

interface CandView { id: string; first: string; last: string; position: string; cls: string; height: number; home_town: string; origin: string; score: number; reasons: string[] }

const cache = new Map<string, Suggestion>();
const SYSTEM = `You compare one college roster listing with candidate portal athletes. Reply with JSON only:
{"candidate_id":"<id or null>","verdict":"merge|no_merge|unsure","fields":["fields that support the verdict"],"reason":"max 16 words"}.
Allowed fields: ${CITE_FIELDS.join(", ")}. A name and position alone are not proof. Use unsure when the evidence is thin or two candidates fit.`;

const FIELD_OF: Record<string, string> = {
  "last name": "last", "last name (one letter off)": "last", "first name": "first", "first name (nickname)": "first", "first initial only": "first",
  position: "position", "position (compatible)": "position", class: "class", height: "height", "height (2 in off)": "height", "previous school": "previous_school", "home town": "home_town",
};

export function rulesSuggest(rec: Record<string, unknown>, cands: CandView[]): Suggestion {
  const top = cands[0];
  if (!top) return { verdict: "no_merge", candidate_id: null, fields: [], reason: "No candidate fits the listing.", tier: "rules", tierNote: "rules" };
  const fields = Array.from(new Set(top.reasons.map((r) => FIELD_OF[r]).filter(Boolean)));
  const missing: string[] = [];
  if (!rec.previous_school) missing.push("previous school is not listed");
  if (!rec.home_town) missing.push("home town is not listed");
  const second = cands[1];
  const close = second && top.score - second.score < 0.15;
  const verdict: Suggestion["verdict"] = top.score >= 0.7 && !close ? "merge" : "unsure";
  const why = `${top.reasons.slice(0, 4).join(", ")} agree${missing.length ? `; ${missing[0]}` : ""}${close ? "; a second candidate is close" : ""}.`;
  return { verdict, candidate_id: top.id, fields, reason: why.charAt(0).toUpperCase() + why.slice(1), tier: "rules", tierNote: "rule-based comparison" };
}

export function checkModel(j: Record<string, unknown>, rec: Record<string, unknown>, views: CandView[], label: string): Suggestion | null {
  const verdict = j.verdict === "merge" || j.verdict === "no_merge" || j.verdict === "unsure" ? j.verdict : null;
  const cid = typeof j.candidate_id === "string" && views.some((v) => v.id === j.candidate_id) ? (j.candidate_id as string) : null;
  const cited = Array.isArray(j.fields) ? (j.fields as unknown[]).map(String).filter((f) => (CITE_FIELDS as readonly string[]).includes(f)) : [];
  const reason = typeof j.reason === "string" ? j.reason.slice(0, 160) : "";
  if (!verdict || !reason || (verdict !== "no_merge" && !cid)) return null;
  const cand = views.find((v) => v.id === cid);
  const agree = new Set((cand?.reasons ?? []).map((r) => FIELD_OF[r]).filter(Boolean));
  const fields = verdict === "no_merge" ? cited : cited.filter((f) => agree.has(f));
  const trimmed = fields.length < cited.length;
  const base = { candidate_id: verdict === "no_merge" ? null : cid, fields, tier: "model" as const };
  const via = `language model via gateway (${label})`;
  if (verdict === "merge" && (!fields.length || !rec.previous_school) && trimmed) {
    const r = rulesSuggest(rec, cand ? [cand] : []);
    return { ...base, verdict: "unsure", fields: r.fields, reason: r.reason, tierNote: `${via}; its cited fields did not match the data, so the explanation comes from the rule comparison` };
  }
  if (trimmed) {
    const r = rulesSuggest(rec, cand ? [cand] : []);
    return { ...base, verdict, reason: r.reason, tierNote: `${via}; fields it cited that do not agree were removed and the explanation comes from the rule comparison` };
  }
  return { ...base, verdict: verdict === "merge" && !fields.length ? "unsure" : verdict, reason, tierNote: via };
}

export async function suggest(recordId: string, visitor: string): Promise<Suggestion | null> {
  const rows = await q<{ fields: Record<string, unknown>; candidates: { athlete_id: string; score: number; reasons: string[] }[] }>(
    "SELECT r.fields, i.candidates FROM review_items i JOIN source_records r ON r.id = i.record_id WHERE i.record_id = $1",
    [recordId],
  );
  if (!rows.length) return null;
  const { fields: rec, candidates } = rows[0];
  const cs = await q<{ id: string; first: string; last: string; position: string; cls: string; height: number; home_town: string; origin: string }>(
    "SELECT a.id, a.first, a.last, a.position, a.cls, a.height, a.home_town, COALESCE(s.name, a.juco_school) AS origin FROM athletes a LEFT JOIN schools s ON s.id = a.school_id WHERE a.id = ANY($1::text[])",
    [candidates.map((c) => c.athlete_id)],
  );
  const views: CandView[] = candidates.map((c) => ({ ...(cs.find((x) => x.id === c.athlete_id)!), score: c.score, reasons: c.reasons }));
  const key = recordId;
  const hit = cache.get(key);
  if (hit) return hit;
  const prompt = `Listing: ${JSON.stringify({ first: rec.first, last: rec.last, sport: rec.sport, position: rec.position, class: rec.class, home_town: rec.home_town ?? null, height: rec.height ? inches(Number(rec.height)) : null, previous_school: rec.previous_school ?? null })}
Candidates: ${JSON.stringify(views.map((v) => ({ id: v.id, first: v.first, last: v.last, position: v.position, class: v.cls, home_town: v.home_town, height: inches(v.height), previous_school: v.origin })))}`;
  let out: Suggestion | null = null;
  const res = await chat(SYSTEM, prompt, visitor, 120, 25000);
  const j = res ? extractJson(res.text) : null;
  if (res && j) out = checkModel(j, rec, views, res.label);
  if (!out) {
    out = rulesSuggest(rec, views);
    out.tierNote = res ? "rule-based comparison (the model reply was not usable)" : "rule-based comparison (model gateway busy or down)";
  }
  if (cache.size > 800) cache.clear();
  cache.set(key, out);
  return out;
}
