import type { Choice, Hit, Part, Plan, Question, Team } from "./api";

export const NAME: Record<Part, string> = {
  rights: "Reading rights", versions: "Old versions", passage: "Passage size", words: "Word list", floor: "Match floor",
};
export const KEEP: Record<Part, string> = {
  rights: "Let teams keep reading rights", versions: "Let teams keep old versions", passage: "Let teams keep passage size",
  words: "Let teams keep word list", floor: "Let teams keep match floor",
};
export const ABOUT: Record<Part, string> = {
  rights: "Does the lookup check that the reader may open a page before it uses it?",
  versions: "May it use pages that a newer one has replaced?",
  passage: "How much of a page does the model get?",
  words: "Trade words that mean the same, such as credit and refund.",
  floor: "How well must a passage match? Below the floor the assistant says it does not know.",
};
export const VALUE: Record<Part, Record<string, string>> = {
  rights: { on: "Check who may read", off: "No check" },
  versions: { current: "Current pages only", all: "Old pages too" },
  passage: { paragraph: "One paragraph", whole: "Start of the page" },
  words: { none: "No list", merged: "One list for all", own: "The team's own list" },
  floor: { "20": "20 percent", "35": "35 percent", "50": "50 percent" },
};
export const OPTIONS: Record<Part, string[]> = {
  rights: ["on", "off"], versions: ["current", "all"], passage: ["paragraph", "whole"], words: ["none", "merged"],
  floor: ["20", "35", "50"],
};

export const PROPOSAL: Plan = {
  rights: { mode: "same", value: "on" }, versions: { mode: "same", value: "current" },
  passage: { mode: "same", value: "paragraph" }, words: { mode: "same", value: "merged" },
  floor: { mode: "same", value: "50" }, changes: {},
};

export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const hours = (n: number) => plural(Math.round(n * 10) / 10, "hour");
export const join = (a: string[]) => (a.length > 1 ? `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}` : a[0] ?? "");
export const choiceText = (p: Part, c: Choice) => (c.mode === "team" ? "Each team keeps its own" : VALUE[p][c.value ?? ""]);

export function reading(q: Question, h: Hit): string {
  if (!h.doc) {
    const why = h.tried ? `Best match ${h.match} percent, below the floor of ${h.floor}.` : "No page it may use holds these words.";
    return `${why} It says it does not know${h.right ? ", which is right." : "."}`;
  }
  if (!h.allowed) return `Shows a page that this reader (${q.reader}) may not see.`;
  if (h.right) return "Right.";
  if (q.expect === null) return "Answers, but should say it does not know.";
  if (h.status === "replaced") return "Wrong: this page has been replaced.";
  if (h.doc === q.expect) return "Right page, wrong passage: the answer is not in it.";
  return `Wrong page. The answer is on ${q.expect}.`;
}

/** Which must-pass failures the plan causes, and which are there today. */
export function mustPass(t: Team): string {
  const old = t.mustFailing - t.mustBroken;
  return [
    t.mustBroken > 0 && `${plural(t.mustBroken, "must-pass question")} would become wrong.`,
    old > 0 && `${plural(old, "must-pass question is", "must-pass questions are")} wrong today and would stay wrong.`,
  ].filter(Boolean).join(" ");
}

export function action(t: Team): { rank: number; title: string; why: string } {
  switch (t.verdict) {
    case "stop": return { rank: 6, title: "Do not move", why: mustPass(t) };
    case "worse": return { rank: 5, title: "Do not move", why: `It loses ${t.broken} and gains ${t.fixed}.` };
    case "first": return { rank: 0, title: "Move first", why: `Today it gets ${plural(t.mustFixed, "must-pass question")} wrong. This plan repairs ${t.mustFixed === 1 ? "it" : "them"}${t.broken ? `, but loses ${plural(t.broken, "other answer")}` : ""}.` };
    case "clear": return { rank: 1, title: "Move", why: `${t.fixed} gained, ${t.broken} lost. Luck alone would do this 1 time in ${Math.round(1 / t.chance)}.` };
    case "unclear": return { rank: 2, title: "Move, then check", why: `${t.fixed} gained, ${t.broken} lost. That can still be luck.` };
    case "few": return { rank: 3, title: "Try it beside the old one", why: `Only ${plural(t.total, "test question")}. Ask for at least 10.` };
    case "same": return { rank: 4, title: "Move last", why: "No answer changes. The gain is that shared faults are fixed once." };
  }
}
