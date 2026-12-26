// The gate between an answer, from a model or from plain rules, and what anyone gets to read.
import { findPeople, list, type Caregiver, type Visit } from "./people.js";
import { kindOf, sentences, type Span } from "./propose.js";
import { CONCERN, HEALTH, praise, SAFETY } from "./words.js";

export type Kind = "thanks" | "concern" | "safety" | "other";
export type Answer = { quote: string; kind: Kind; caregiverIds: string[] }[];
export type Route = "send" | "private" | "hold" | "manager" | "safety" | "none";
export type Piece = Span & {
  text: string;
  route: Route;
  caregiverIds: string[];
  candidates: string[];
  reasons: string[];
  publicText: string;
  private: boolean;
  leftOut: boolean;
  team: boolean;
};
export type Checked = { pieces: Piece[]; rejected: { quote: string; why: string }[] };

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Find a quote even when the answer changed its spaces or its quotation marks, but no other character. */
function locate(text: string, quote: string, taken: Span[]): Span | null {
  const words = quote.trim().split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const rx = new RegExp(words.map((w) => escape(w).replace(/['’‘]/g, "['’‘]").replace(/["“”]/g, '["“”]')).join("\\s+"), "g");
  for (const m of text.matchAll(rx)) {
    const s = { start: m.index, end: m.index + m[0].length };
    if (!taken.some((t) => t.start < s.end && s.start < t.end)) return s;
  }
  return null;
}

export function mask(text: string, visit: Visit): string {
  const own = visit.patient.split(/\s+/).filter((n) => n.length > 1).map(escape).join("|");
  return text
    .replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, "[removed]")
    .replace(/\b(room|bed|rm)\.?\s*#?\s*\d+\w?\b/gi, "[removed]")
    .replace(/\b\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}\b/g, "[removed]")
    .replace(/\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2}(st|nd|rd|th)?(,?\s+\d{4})?\b/gi, "[removed]")
    .replace(/\+?\(?\d[\d\s().-]{5,}\d/g, "[removed]")
    .replace(new RegExp(`(?<![\\p{L}])(${own})(?![\\p{L}])`, "giu"), "[removed]");
}

export function check(text: string, visit: Visit, people: Caregiver[], answer: Answer): Checked {
  const rejected: Checked["rejected"] = [];
  const taken: (Span & { item: Answer[number] | null })[] = [];
  for (const item of answer) {
    const at = locate(text, item.quote, taken);
    if (at) taken.push({ ...at, item });
    else {
      const twice = locate(text, item.quote, []);
      rejected.push({ quote: item.quote, why: twice ? "This part was already used." : "The patient did not write this." });
    }
  }
  taken.sort((a, b) => a.start - b.start);
  const gaps: Span[] = [];
  let at = 0;
  for (const t of [...taken, { start: text.length, end: text.length }]) {
    if (t.start > at) gaps.push(...sentences(text, at, t.start));
    at = Math.max(at, t.end);
  }
  const spans = [...taken, ...gaps.map((g) => ({ ...g, item: null }))].sort((a, b) => a.start - b.start);

  const whole = sentences(text);
  let before: string[] | null = null;
  return {
    rejected,
    pieces: spans.map((s): Piece => {
      const said = text.slice(s.start, s.end);
      const who = findPeople(said, visit, people, before);
      if (who.clear) before = who.ids;
      const piece: Piece = {
        start: s.start, end: s.end, text: said, caregiverIds: [], candidates: [], reasons: [], route: "hold",
        publicText: mask(said, visit), private: HEALTH.test(said), leftOut: !s.item, team: false,
      };
      const nameOf = (id: string) => people.find((c) => c.id === id)?.name ?? id;
      const go = (route: Route, why: string) => {
        piece.route = route;
        piece.reasons.push(why);
        return piece;
      };
      if (piece.leftOut) piece.reasons.push("The answer left this part out.");
      const kind = s.item?.kind ?? kindOf(said);
      const { found, denied } = praise(said);

      const harm = SAFETY.exec(said);
      if (harm) return go("safety", `"${harm[0]}" may be a safety event${kind === "thanks" ? ", even though the answer calls it thanks" : ""}.`);
      if (kind === "safety") return go("safety", "The answer sees a safety event here.");
      const bad = CONCERN.exec(said);
      if (bad && found) return go("hold", `It holds praise and a complaint ("${bad[0]}") in one part.`);
      if (kind === "concern" || bad || (denied && !found)) return go("manager", bad ? `"${bad[0]}" is a complaint about care.` : "It reads as a complaint about care.");
      if (kind === "other") {
        return found ? go("hold", "The answer says there is nothing here, but it holds a word of thanks.") : go("none", "A plain fact. Nothing to pass on.");
      }
      if (!found) return go("hold", "The answer calls this thanks, but no word of thanks is in it.");

      piece.caregiverIds = who.ids;
      piece.candidates = who.open;
      if (!who.clear) return go("hold", who.why);
      const told = s.item?.caregiverIds ?? who.ids;
      if (who.ids.length !== told.length || who.ids.some((x) => !told.includes(x))) {
        piece.candidates = [...new Set([...who.ids, ...told])];
        piece.caregiverIds = [];
        return go("hold", `The text points to ${who.ids.length ? list(who.ids.map(nameOf)) : "the whole team"}. The answer said ${told.length ? list(told.map(nameOf)) : "nobody"}.`);
      }
      const own = whole.find((w) => w.start <= s.start && s.end <= w.end);
      const rest = own ? text.slice(own.start, s.start) + " | " + text.slice(s.end, own.end) : "";
      if (SAFETY.test(rest)) {
        piece.candidates = who.ids;
        return go("hold", `${who.why} It shares a sentence with a possible safety event, so a person reads it first.`);
      }
      piece.team = who.team;
      if (piece.private) return go("private", `${who.why} It names a treatment, so only ${who.team ? "the unit manager" : list(who.ids.map(nameOf))} can read it.`);
      return go("send", who.why);
    }),
  };
}
