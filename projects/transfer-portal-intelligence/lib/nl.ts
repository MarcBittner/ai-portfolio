import { CONFERENCES, SCHOOLS, STATES } from "./domain";
import { type Filters, validateFilters, describeFilters } from "./filters";
import { chat, extractJson } from "./llm";

export interface NlResult {
  filters: Filters;
  unknown: string[];
  rejected: string[];
  tier: "model" | "rules";
  tierNote: string;
  summary: string[];
}

const POS_WORDS: [RegExp, string[], string?][] = [
  [/\bquarterbacks?\b|\bqbs?\b/, ["QB"], "Football"],
  [/\brunning ?backs?\b|\brbs?\b/, ["RB"], "Football"],
  [/\b(?:wide )?receivers?\b|\bwrs?\b|\bwideouts?\b/, ["WR"], "Football"],
  [/\btight ?ends?\b|\btes?\b/, ["TE"], "Football"],
  [/\bo-?line(?:men|man)?\b|\boffensive line(?:men|man)?\b|\bols?\b/, ["OL"], "Football"],
  [/\bd-?line(?:men|man)?\b|\bdefensive line(?:men|man)?\b|\bedge\b|\bdls?\b/, ["DL"], "Football"],
  [/\blinebackers?\b|\blbs?\b/, ["LB"], "Football"],
  [/\bcorner ?backs?\b|\bcorners?\b|\bcbs?\b/, ["CB"], "Football"],
  [/\bsafet(?:y|ies)\b/, ["S"], "Football"],
  [/\bpoint guards?\b/, ["PG"], "Basketball"],
  [/\bshooting guards?\b/, ["SG"], "Basketball"],
  [/\bsmall forwards?\b/, ["SF"], "Basketball"],
  [/\bpower forwards?\b/, ["PF"], "Basketball"],
  [/\bguards?\b/, ["PG", "SG"], "Basketball"],
  [/\bforwards?\b/, ["SF", "PF"], "Basketball"],
  [/\bcenters?\b/, ["C"], "Basketball"],
  [/\bcatchers?\b/, ["C"], "Baseball"],
  [/\bpitchers?\b/, ["RHP", "LHP"], "Baseball"],
  [/\bright-?handed pitchers?\b|\brighties\b|\brighty\b/, ["RHP"], "Baseball"],
  [/\bleft-?handed pitchers?\b|\blefties\b|\blefty\b/, ["LHP"], "Baseball"],
  [/\binfielders?\b/, ["IF"], "Baseball"],
  [/\boutfielders?\b/, ["OF"], "Baseball"],
];
const CLASS_WORDS: [RegExp, string][] = [
  [/\bfreshm[ae]n\b|\bfr\b/, "FR"], [/\bsophomores?\b|\bsoph\b/, "SO"], [/\bjuniors?\b|\bjr\b/, "JR"], [/\bseniors?\b|\bsr\b/, "SR"], [/\bgrad(?:uate)?s?\b/, "GR"],
];
const STOP = new Set("a an the from in who are is with of and or at to for show me find list players player athletes athlete guys all any that still have has left years year eligibility eligible who's get give need needs looking top best on by be as it its their there".split(" "));

export function ruleParse(textIn: string): NlResult {
  let text = ` ${textIn.toLowerCase().replace(/[“”"]/g, '"')} `;
  const f: Record<string, unknown> = {};
  const eat = (re: RegExp, fn: (m: RegExpMatchArray) => void) => {
    const m = text.match(re);
    if (m) {
      fn(m);
      text = text.replace(re, " ");
    }
  };
  eat(/(?:taller than|over|at least|above)\s+(\d)\s*(?:'|’|-|ft\.?|feet)\s*(\d{1,2})?\s*"?/, (m) => { f.height_min = Number(m[1]) * 12 + Number(m[2] ?? 0); });
  eat(/(?:shorter than|under|at most|below)\s+(\d)\s*(?:'|’|-|ft\.?|feet)\s*(\d{1,2})?\s*"?/, (m) => { f.height_max = Number(m[1]) * 12 + Number(m[2] ?? 0); });
  eat(/(?:at least\s+)?(\d)\+?\s+(?:more\s+)?years?(?:\s+of)?(?:\s+eligibility)?(?:\s+left|\s+remaining)?/, (m) => { f.elig_min = Number(m[1]); });
  eat(/(?:with|has|have|having)\s+an?\s+agent|represented|with agents?/, () => { f.agent = "yes"; });
  eat(/(?:with no|without an?|no)\s+agent|unrepresented/, () => { f.agent = "no"; });
  eat(/\buncommitted\b|\bin the portal\b|\bavailable\b|\bstill in the portal\b|\bunsigned\b/, () => { f.status = "portal"; });
  eat(/\bcommitted\b|\bhave committed\b/, () => { f.status = "committed"; });
  eat(/\bnot in the portal\b|\bon (?:a )?rosters?\b|\brostered\b/, () => { f.status = "rostered"; });
  eat(/\belite\b/, () => { f.prod = "Elite"; });
  eat(/\bhigh[- ]production\b/, () => { f.prod = "High"; });
  for (const [re, ids, sport] of POS_WORDS) {
    const m = text.match(re);
    if (m) {
      f.position = Array.from(new Set([...(Array.isArray(f.position) ? (f.position as string[]) : []), ...ids]));
      if (!f.sport && sport && !/\bcenters?\b/.test(m[0])) f.sport = sport;
      text = text.replace(re, " ");
    }
  }
  for (const s of ["football", "basketball", "baseball"]) eat(new RegExp(`\\b${s}\\b`), () => { f.sport = s[0].toUpperCase() + s.slice(1); });
  const cl: string[] = [];
  for (const [re, c] of CLASS_WORDS) eat(re, () => cl.push(c));
  if (cl.length) f.cls = cl;
  for (const c of CONFERENCES) {
    const key = c.name.toLowerCase().replace(/ (conference|league|union)$/, "");
    eat(new RegExp(`\\b${key.replace(/[-]/g, "[- ]")}\\b(?: (?:conference|league|union))?`), () => { f.conf = c.id; });
  }
  for (const s of SCHOOLS) eat(new RegExp(`\\b${s.name.toLowerCase().replace(/[.&]/g, "\\$&")}\\b`), () => { f.school = s.id; });
  const states: string[] = [];
  for (const [code, name] of Object.entries(STATES)) {
    eat(new RegExp(`\\b${name.toLowerCase()}\\b`), () => states.push(code));
  }
  for (const m of textIn.match(/\b[A-Z]{2}\b/g) ?? []) if (STATES[m] && m !== "IN") { states.push(m); text = text.replace(new RegExp(`\\b${m.toLowerCase()}\\b`), " "); }
  if (states.length) f.state = Array.from(new Set(states));
  const leftovers = text.split(/[^a-z0-9'’\-]+/).filter((w) => w && !STOP.has(w) && !/^\d+$/.test(w));
  const v = validateFilters(f);
  return { filters: v.filters, unknown: leftovers, rejected: v.rejected, tier: "rules", tierNote: "rule-based parser", summary: describeFilters(v.filters) };
}

const SYSTEM = `You turn a college athletic recruiter's request into search filters. Reply with JSON only, no prose.
Allowed keys: sport (Football|Basketball|Baseball), position (list of QB RB WR TE OL DL LB CB S PG SG SF PF C RHP LHP IF OF), cls (list of FR SO JR SR GR),
elig_min (0-4 years of eligibility left), conf (one of: ${CONFERENCES.map((c) => c.name).join("; ")}), state (list of two-letter codes), status (list of rostered|portal|committed; "uncommitted" means portal),
height_min and height_max (inches), stat_min (number), agent (yes|no), q (name text), prod (list of Elite High Solid Developing).
Add "unknown_terms": a list of words in the request you could not map to any key. Never invent keys.`;

export async function parseQuery(text: string, visitor: string): Promise<NlResult> {
  const clean = text.slice(0, 300);
  const rules = ruleParse(clean);
  const res = await chat(SYSTEM, clean, visitor, 160, 12000);
  if (res) {
    const j = extractJson(res.text);
    if (j) {
      const { unknown_terms, ...rest } = j as Record<string, unknown>;
      const v = validateFilters(rest);
      if (Object.keys(v.filters).length) {
        const modelOnly = Object.keys(v.filters).filter((k) => !(k in rules.filters));
        const take = rules.unknown.length > 0 ? modelOnly.filter((k) => ["sport", "position", "conf", "state", "status", "prod"].includes(k)) : [];
        const merged = validateFilters({ ...Object.fromEntries(take.map((k) => [k, (v.filters as Record<string, unknown>)[k]])), ...rules.filters }).filters;
        const stray = new Set(rules.unknown);
        const unk = rules.unknown.length ? (Array.isArray(unknown_terms) ? unknown_terms.map((x) => String(x).slice(0, 30).toLowerCase()).filter((t) => stray.has(t)) : rules.unknown).slice(0, 8) : [];
        const left = modelOnly.filter((k) => !take.includes(k));
        return {
          filters: merged, unknown: unk, tier: "model",
          rejected: [...v.rejected.filter((r) => take.some((k) => r.startsWith(`${k}:`))), ...left.map((k) => `model suggested ${k}, which is not in your words, so it was left out`)],
          tierNote: `language model via gateway (${res.label}); every filter is checked against your words${take.length ? `, the model added ${take.join(", ")}` : ", the model added nothing the rules had missed"}`,
          summary: describeFilters(merged),
        };
      }
    }
    return { ...rules, tierNote: "rule-based parser (the model reply was not usable)" };
  }
  return { ...rules, tierNote: "rule-based parser (model gateway busy or down)" };
}
