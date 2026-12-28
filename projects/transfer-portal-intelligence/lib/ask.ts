import { type AthleteCard, inches, searchAthletes, withNames } from "./queries";
import { statText } from "./domain";
import { type Filters, describeFilters, filtersToQuery } from "./filters";
import { MODEL_LABEL, claudeJson, list, obj } from "./claude";

export interface Pick { id: string; name: string; pos?: string; why: string }
export interface Answer { answer: string; picks: Pick[]; caveat: string; read: number; total: number; by: string }

const SCHEMA = obj({
  answer: { type: "string" },
  picks: list(obj({ id: { type: "string" }, why: { type: "string" } })),
  caveat: { type: "string" },
});
const SYSTEM = `You help a college recruiting coach use a transfer portal database. All athletes and schools are fictional.
You get the coach's question, the filters already applied, and the athletes that matched. Answer the question from those rows only.
- answer: two sentences at most. Start with the actual answer: a name, a count, or a comparison.
- picks: up to 5 athletes, best first, that fit what was asked. Leave it empty when the question is not about finding athletes.
- why: one short sentence using facts from that athlete's row. Prefer what separates them from the others: production, key stat, size, eligibility left, status.
- caveat: one short sentence if part of the question is not in the data (for example film grades, GPA, speed, three-point shooting), or if you only saw part of the matches. Otherwise an empty string.
Key stats are only comparable within one position.
Status "portal" means uncommitted and available; "committed" and "rostered" athletes are not available, so say so if you pick one.
Write plainly for a coach. Write names, never ids. Never invent a fact, a school or an athlete.`;

const cell = (a: AthleteCard) => ({
  id: a.id, name: `${a.first} ${a.last}`, sport: a.sport, position: a.position, class: a.cls, years_left: a.elig_left, height: inches(a.height), weight_lb: a.weight,
  home: a.home_town, status: a.status, from: a.origin_name ?? a.juco_school, now_at: a.status === "portal" ? null : a.cur_name, agent: a.agent, stat: statText(a.stat_value, a.stat_label), production: a.prod,
});

// A pick is shown only if the athlete was in the rows and every number in the sentence appears in that athlete's row.
export function checkPicks(raw: unknown, rows: AthleteCard[]): Pick[] {
  const by = new Map(rows.map((r) => [r.id, r]));
  const out: Pick[] = [];
  for (const p of Array.isArray(raw) ? raw : []) {
    const a = by.get(String(p?.id));
    if (!a || out.some((x) => x.id === a.id) || out.length === 5) continue;
    const known = new Set<string>([...(JSON.stringify(cell(a)).match(/\d+(?:\.\d+)?/g) ?? []), statText(a.stat_value, a.stat_label).split(" ")[0].replace(/\.0$/, "")]);
    const why = String(p.why ?? "").slice(0, 260);
    const grounded = (why.replace(/(\d),(\d)/g, "$1$2").match(/\d+(?:\.\d+)?/g) ?? []).every((n) => known.has(n));
    out.push({ id: a.id, name: `${a.first} ${a.last}`, why: grounded && why ? why : `${a.position}, ${a.cls}, ${inches(a.height)}, ${a.weight} lb, ${statText(a.stat_value, a.stat_label)}, ${a.prod.toLowerCase()} production.` });
  }
  return out;
}

// The summary is the first field of the reply, so it can be shown before the rest has arrived.
export function partialAnswer(json: string): string {
  const m = json.match(/^\s*\{\s*"answer"\s*:\s*"((?:[^"\\]|\\(?:u[0-9a-fA-F]{4}|[^u]))*)/);
  return m ? JSON.parse(`"${m[1]}"`) : "";
}

/** Words in a question that are finer than the data. */
export function coarse(question: string): string[] {
  const m = question.toLowerCase().match(/\b(left|right) (tackle|guard)s?\b/);
  return m ? [`Our data says offensive line, not ${m[0].replace(/s$/, "")}.`] : [];
}

const GRADE = ["Elite", "High", "Solid", "Developing"];
export const bestFirst = (rows: AthleteCard[]) => [...rows].sort((a, b) => GRADE.indexOf(a.prod) - GRADE.indexOf(b.prod) || Number(b.stat_value) - Number(a.stat_value) || a.id.localeCompare(b.id));

/** The answer made by rules from the same rows, shown when no model answers. */
export function ruleAnswer(question: string, rows: AthleteCard[], total: number, unused: string[] = []): { answer: string; picks: Pick[]; cant: string[]; gap?: string } {
  const picks = bestFirst(rows).slice(0, 5).map((a) => ({
    id: a.id, name: `${a.first} ${a.last}`, pos: a.position,
    why: `${a.prod} production: ${statText(a.stat_value, a.stat_label)}, listed at ${inches(a.height)} and ${a.weight} pounds.`,
  }));
  const answer = picks.length ? `${total} invented ${total === 1 ? "player matches" : "players match"}. ${picks[0].name} is first on the list.` : "Nobody matches all of that. Remove a filter below to widen the search.";
  const cant = [...coarse(question), "Best here means the production grade of the invented season, then his main number. It does not say whether he may play.", ...(unused.length ? [`We did not use these words: ${unused.join(", ")}.`] : [])];
  return { answer, picks, cant, gap: coarse(question)[0] };
}

const cache = new Map<string, Answer>();

export async function answer(question: string, f: Filters, vid: string, day: number, onPartial: (text: string) => void = () => {}): Promise<Answer | null> {
  const q = question.trim().slice(0, 300);
  if (!q) return null;
  const key = `${vid}|${day}|${filtersToQuery(f)}|${q.toLowerCase()}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const pages = await Promise.all([1, 2, 3, 4].map((p) => searchAthletes(vid, day, f, p)));
  const rows = pages.flatMap((p) => p.rows);
  const total = pages[0].total;
  const prompt = `Question: ${JSON.stringify(q)}
Filters applied: ${describeFilters(f).join("; ") || "none"}
Matches: ${total} in total, ${rows.length} shown below.
${rows.map((r) => JSON.stringify(cell(r))).join("\n")}`;
  const j = await claudeJson(SYSTEM, prompt, SCHEMA, vid, (json) => onPartial(withNames(partialAnswer(json), rows).slice(0, 500)));
  if (!j || typeof j.answer !== "string" || !j.answer) return null;
  const out: Answer = { answer: withNames(j.answer, rows).slice(0, 500), picks: checkPicks(j.picks, rows), caveat: String(j.caveat ?? "").slice(0, 300), read: rows.length, total, by: MODEL_LABEL };
  if (cache.size > 500) cache.clear();
  cache.set(key, out);
  return out;
}
