import type { Guide, Result, Sentence, Work } from "./types";

/** The server counts characters, JavaScript counts UTF-16 units. An emoji is one or two. */
export function splice(text: string, start: number, end: number, insert: string): string {
  const chars = Array.from(text);
  return chars.slice(0, start).join("") + insert + chars.slice(end).join("");
}

export function rewrite(work: Work, guideId: string, s: Sentence, wording: string): Work {
  return {
    ...work,
    documents: work.documents.map((d) =>
      d.id === guideId ? { ...d, text: splice(d.text, s.start, s.end, wording.trim()) } : d,
    ),
  };
}

export function rewriteAll(work: Work, guide: Guide): Work {
  const fixes = sentencesOf(guide).filter((s) => s.suggestion).reverse();
  return fixes.reduce((w, s) => rewrite(w, guide.id, s, s.suggestion as string), work);
}

export function sentencesOf(guide: Guide): Sentence[] {
  return guide.blocks.flatMap((b) => b.sentences);
}

const URGENT = new Set(["money", "duration", "approver", "order", "permission", "required"]);

/** The sentence to look at first: a wrong rule before a wrong label. */
export function firstProblem(guide: Guide): Sentence | null {
  const open = sentencesOf(guide).filter((s) => ["false", "hold", "check"].includes(s.verdict));
  return (
    open.find((s) => s.claims.some((c) => c.verdict === "false" && URGENT.has(c.kind))) ??
    open[0] ??
    null
  );
}

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function headline(result: Result): string {
  const bad = (g: Guide) => g.tally.false + g.tally.hold;
  const wrong = result.documents.reduce((n, g) => n + g.tally.false, 0);
  const held = result.documents.reduce((n, g) => n + g.tally.hold, 0);
  const guides = result.documents.filter((g) => bad(g) > 0).length;
  if (!result.documents.length) return "No guides loaded.";
  if (!wrong && !held) {
    const open = result.documents.filter((g) => g.blockers.length).length;
    return open
      ? `No sentence is false in ${result.live}. ${plural(open, "guide still needs", "guides still need")} a look.`
      : `Every guide matches release ${result.live}.`;
  }
  const parts = [];
  if (wrong) parts.push(`${plural(wrong, "sentence is", "sentences are")} false`);
  if (held) parts.push(`${held} ${wrong ? "" : held === 1 ? "sentence " : "sentences "}cannot be settled yet`);
  return `Release ${result.live} is live. ${parts.join(" and ")} in ${plural(guides, "guide")}.`;
}

const MONTHS = "Jan.,Feb.,March,April,May,June,July,Aug.,Sept.,Oct.,Nov.,Dec.".split(",");
const DAYS = "Sunday,Monday,Tuesday,Wednesday,Thursday,Friday,Saturday".split(",");

export function day(iso: string, weekday = false): string {
  const [y, m, d] = iso.split("-").map(Number);
  const name = DAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
  return `${weekday ? `${name}, ` : ""}${MONTHS[m - 1]} ${d}`;
}

export function clock(daysLeft: number | null): string {
  if (daysLeft === null) return "";
  if (daysLeft < 0) return `${plural(-daysLeft, "business day")} late`;
  if (daysLeft === 0) return "due today";
  return `${plural(daysLeft, "business day")} left`;
}

export function pieces(text: string): { bold: boolean; text: string }[] {
  return text
    .split(/(\*\*.+?\*\*)/)
    .filter(Boolean)
    .map((t) =>
      t.startsWith("**") && t.endsWith("**") && t.length > 4
        ? { bold: true, text: t.slice(2, -2) }
        : { bold: false, text: t },
    );
}
