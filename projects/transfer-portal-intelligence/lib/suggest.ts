import { WORLD_VERSION } from "./gen";
import { keep, kept } from "./kept";
import { chat, extractJson } from "./llm";
import { MODEL_LABEL, claudeJson, list, obj, orNull } from "./claude";
import { rows as rpcRows } from "./db";
import { inches, withNames } from "./queries";

export const CITE_FIELDS = ["first", "last", "sport", "position", "class", "home_town", "height", "previous_school"] as const;

export interface Suggestion {
  verdict: "merge" | "no_merge" | "unsure";
  candidate_id: string | null;
  fields: string[];
  reason: string;
  tier: "model" | "rules";
  tierNote: string;
  against?: string;
}

interface CandView { id: string; first: string; last: string; position: string; cls: string; height: number; home_town: string; origin: string; score: number; reasons: string[] }

const SYSTEM = `You compare one college roster listing with candidate portal athletes. Reply with JSON only:
{"candidate_id":"<id or null>","verdict":"merge|no_merge|unsure","fields":["fields that support the verdict"],"reason":"max 16 words"}.
Allowed fields: ${CITE_FIELDS.join(", ")}. A name and position alone are not proof. Use unsure when the evidence is thin or two candidates fit.`;

const CLAUDE_SCHEMA = obj({
  candidate_id: orNull({ type: "string" }), verdict: { type: "string", enum: ["merge", "no_merge", "unsure"] },
  fields: list({ type: "string", enum: [...CITE_FIELDS] }), reason: { type: "string" }, against: { type: "string" },
});
const CLAUDE_SYSTEM = `A school listed a new transfer on its roster. Decide which transfer portal athlete, if any, the listing is. A person approves your suggestion, so be useful and honest. All people are fictional.
Listings have typos, nicknames, initials, missing fields and small position or height changes. Known traps: brothers from the same home town, two athletes with the same name, and a namesake in another sport.
- verdict: "merge" when the evidence points to one candidate and nothing important contradicts it; "no_merge" when every candidate is contradicted by the listing; "unsure" when two candidates fit about equally or too little is listed to tell.
- candidate_id: the candidate you mean; for "unsure", the stronger one; null for "no_merge".
- fields: only fields where the listing and that candidate agree, allowing for a typo, nickname or initial. A class or a height that differs does not agree.
- reason: at most 30 words. Name the evidence that decides it and quote the values, for example "Same home town, Tyler, TX, and same previous school". Matching name and position alone is weak.
- against: at most 20 words on what a person should check first, such as a value that differs or a field that is missing. Empty string if there is nothing.
A field missing from the listing is not a contradiction. Write names, never ids.`;

const FIELD_OF: Record<string, string> = {
  "last name": "last", "last name (one letter off)": "last", "first name": "first", "first name (nickname)": "first", "first initial only": "first",
  position: "position", class: "class", height: "height", "previous school": "previous_school", "home town": "home_town",
};

export function rulesSuggest(rec: Record<string, unknown>, cands: CandView[]): Suggestion {
  const top = cands[0];
  if (!top) return { verdict: "no_merge", candidate_id: null, fields: [], reason: "No candidate fits the listing.", tier: "rules", tierNote: "rules" };
  const fields = Array.from(new Set(top.reasons.map((r) => FIELD_OF[r]).filter(Boolean)));
  const missing: string[] = [];
  if (!rec.previous_school) missing.push("previous school is not listed");
  if (!rec.home_town) missing.push(rec.home_state ? `the listing gives only his home state, ${rec.home_state}` : "home town is not listed");
  const second = cands[1];
  const close = second && top.score - second.score < 0.15;
  const verdict: Suggestion["verdict"] = top.score >= 0.7 && !close ? "merge" : "unsure";
  const said = top.reasons.filter((r) => FIELD_OF[r]).slice(0, 4).map((r) => (r === "first initial only" ? "first initial" : r));
  const why = `${said.length > 1 ? `${said.slice(0, -1).join(", ")} and ${said[said.length - 1]} agree` : said.length ? `${said[0]} agrees` : "little agrees"}${missing.length ? `; ${missing[0]}` : ""}${close ? "; a second candidate is close" : ""}.`;
  return { verdict, candidate_id: top.id, fields, reason: why.charAt(0).toUpperCase() + why.slice(1), tier: "rules", tierNote: "rule-based comparison" };
}

export function checkModel(j: Record<string, unknown>, rec: Record<string, unknown>, views: CandView[], label: string): Suggestion | null {
  const verdict = j.verdict === "merge" || j.verdict === "no_merge" || j.verdict === "unsure" ? j.verdict : null;
  const known = typeof j.candidate_id === "string" && views.some((v) => v.id === j.candidate_id) ? (j.candidate_id as string) : null;
  const cid = known ?? (verdict === "unsure" && j.candidate_id == null ? views[0]?.id ?? null : null);
  const cited = Array.isArray(j.fields) ? (j.fields as unknown[]).map(String).filter((f) => (CITE_FIELDS as readonly string[]).includes(f)) : [];
  const reason = typeof j.reason === "string" ? withNames(j.reason, views).slice(0, 400) : "";
  if (!verdict || !reason || (verdict !== "no_merge" && !cid)) return null;
  const cand = views.find((v) => v.id === cid);
  // Candidates in another sport are ruled out before a person or a model sees them.
  const agree = new Set(["sport", ...(cand?.reasons ?? []).map((r) => FIELD_OF[r]).filter(Boolean)]);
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
  const rows = await rpcRows<{ fields: Record<string, unknown>; candidates: { athlete_id: string; score: number; reasons: string[] }[]; cands: { id: string; first: string; last: string; position: string; cls: string; height: number; home_town: string; origin: string }[] }>("tpi_review_suggest", { p_record: recordId });
  if (!rows.length) return null;
  const { fields: rec, candidates, cands: cs } = rows[0];
  const views: CandView[] = candidates.map((c) => ({ ...(cs.find((x) => x.id === c.athlete_id)!), score: c.score, reasons: c.reasons }));
  const key = `match|${MODEL_LABEL}|${WORLD_VERSION}|${recordId}`;
  const hit = await kept<Suggestion>(key);
  if (hit) return hit;
  const prompt = `Listing: ${JSON.stringify({ first: rec.first, last: rec.last, sport: rec.sport, position: rec.position, class: rec.class, home_town: rec.home_town ?? null, height: rec.height ? inches(Number(rec.height)) : null, previous_school: rec.previous_school ?? null })}
Candidates: ${JSON.stringify(views.map((v) => ({ id: v.id, first: v.first, last: v.last, position: v.position, class: v.cls, home_town: v.home_town, height: inches(v.height), previous_school: v.origin })))}`;
  let out: Suggestion | null = null;
  const c = await claudeJson(CLAUDE_SYSTEM, `${prompt}\nWhat the matching rules found to agree: ${JSON.stringify(views.map((v) => ({ id: v.id, agrees_on: v.reasons, score: v.score })))}`, CLAUDE_SCHEMA, visitor);
  if (c) {
    out = checkModel(c, rec, views, MODEL_LABEL);
    if (out) out = { ...out, tierNote: out.tierNote.replace("language model via gateway (" + MODEL_LABEL + ")", MODEL_LABEL), against: typeof c.against === "string" ? withNames(c.against, views).slice(0, 300) : "" };
  }
  const res = out ? null : await chat(SYSTEM, prompt, visitor, 120, 25000);
  const j = res ? extractJson(res.text) : null;
  if (res && j) out = checkModel(j, rec, views, res.label);
  if (!out) {
    out = rulesSuggest(rec, views);
    out.tierNote = c || res ? "rule-based comparison (the model reply was not usable)" : "rule-based comparison (no model answered)";
  }
  if (out.tier === "model") await keep(key, out);
  return out;
}
