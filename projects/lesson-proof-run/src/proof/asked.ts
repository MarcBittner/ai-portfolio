/**
 * Does the question ask for what the calculation gives? "6 crates with 7 parts in each. How many crates are there?" has
 * the right numbers for 6 × 7 and the wrong question. The rules compare what each number counts with what is asked for.
 * When they do not fit, the story counts as unreadable and a person reads it.
 */
export type Told = {
  /** what the numbers do in the story: each is an index into the numbers of the text */
  facts: { f: string; n: number[] }[];
  statements: string[];
  question: string;
};

const HOLDS = "has|have|had|starts?|started|picks?|picked|bakes?|baked|collects?|collected|makes?|made|buys?|bought|counts?|counted|finds?|found|reads?|scores?|scored|sees?|saw|plants?|planted|carries|carry|holds?|sells?|sold|paints?|draws?|catches|caught|gets?|got|gives?|gave|loses?|lost|eats?|ate|uses?|used|spends?|spent|takes?|took|costs?|weighs?|needs?|contains?|cooks?|drinks?|drank|breaks?|broke";
const VERB = new RegExp(`^(${HOLDS})$`);
/** Ends the words that say what a number counts. */
const ENDS = new RegExp(`^(${HOLDS}|in|on|at|of|off|into|onto|between|among|to|by|from|for|with|and|or|then|that|which|who|is|are|was|were|be|do|does|did|will|would|can|there|left|remain|remaining|still|now|altogether|each|every|it|they|them|he|she|away|home|out|up|down|sits?|graze|swims?|swam|play|plays|rides?|rode|travels?|runs?|ran|walks?|walked|jumps?|fly|flew|go|goes|went|get|leave|leaves|roll|melt|melted|pop|fall|falls|fell|land|landed|come|comes|came|joins?|joined|arrives?|arrived|added|shared?|shares|splits?|divided?|divides|deals?|dealt|puts?|packs?|packed|sorts?|sorted|colder|warmer|cooler|hotter|long|wide|tall|deep|high)$`);
const SKIPPED = /^(the|a|an|more|other|new|equal|full|loose|total|same|of)$/;
const PRONOUN = /^(he|she|it|they|we|you|i|this|these|those)$/;
const FILLER = /^(the|a|an|of|in|on|at|to|are|is|was|were|be|been|have|has|had|and|or|only|children|people)$/;

const ODD_ONES: Record<string, string> = { children: "child", people: "person", men: "man", women: "woman", mice: "mouse", geese: "goose", feet: "foot", teeth: "tooth", leaves: "leaf", shelves: "shelf", loaves: "loaf", halves: "half" };
export const single = (w: string) => ODD_ONES[w] ?? w.replace(/ies$/, "y").replace(/(ch|sh|x|ss)es$/, "$1").replace(/([^s])s$/, "$1");

/** The naming words at the start of a text, at most three: "red cars and 7 blue cars" gives red, car. */
function named(text: string): string[] {
  const out: string[] = [];
  for (const w of text.trim().split(/\s+/)) {
    if (!w || !/^[a-z'-]+$/.test(w) || ENDS.test(w)) break;
    if (!SKIPPED.test(w)) out.push(single(w));
    if (out.length === 3) break;
  }
  return out;
}
const covers = (asked: string[], thing: string[]) => thing.length === 0 || asked.every((w) => thing.includes(w));
const touches = (asked: string[], thing: string[]) => asked.some((w) => thing.includes(w));

export function asksForSomethingElse({ facts, statements, question }: Told): boolean {
  const sentences = [...statements, question];
  const after = (i: number) => { const s = sentences.find((x) => x.includes(`#${i}#`)) ?? ""; return s.slice(s.indexOf(`#${i}#`) + `#${i}#`.length); };
  const thing = (i: number) => named(after(i));
  const asked = named(/\bhow (?:many|much) (.*)$/.exec(question)?.[1] ?? "");
  const kinds = new Set(facts.map((f) => f.f));

  if (kinds.has("part")) return otherPart(facts.find((f) => f.f === "part")!.n, after, question);
  if (kinds.has("rect")) return false;
  const changes = facts.filter((f) => f.f === "more" || f.f === "fewer").map((f) => thing(f.n[0]!));
  if (otherOwner(facts, statements, question)) return true;

  if (kinds.has("share") || kinds.has("shareBy")) {
    const [whole, groups] = [thing(facts[0]!.n[0]!), thing(facts.at(-1)!.n.at(-1)!)];
    if (!asked.length) return false;
    if (/\b(each|every|one)\b/.test(question)) return touches(asked, groups) && !covers(asked, whole);
    return touches(asked, whole) || touches(asked, groups);
  }
  const holder = facts.find((f) => f.f === "groups")?.n[0] ?? (kinds.has("each") ? facts.find((f) => f.f === "have")?.n[0] : undefined);
  if (holder !== undefined) {
    const inEach = thing(facts.find((f) => f.f === "groups")?.n[1] ?? facts.find((f) => f.f === "each")!.n[0]!);
    const groups = thing(holder);
    const per = named(/\b(?:each|every) (.*)$/.exec(statements.join(" . "))?.[1] ?? "");
    // "24 eggs. Each box holds 6 eggs." counts the same thing twice: that is a division
    if (groups.length && inEach.length && covers(groups, inEach)) return true;
    if (!asked.length) return changes.some((c) => c.length > 0 && inEach.length > 0 && !covers(c, inEach));
    if ((touches(asked, groups) || touches(asked, per)) && !(inEach.length && covers(asked, inEach))) return true;
    return [inEach, ...changes].some((x) => touches(asked, x)) && ![inEach, ...changes].every((x) => covers(asked, x));
  }
  const all = facts.filter((f) => f.f === "have").map((f) => thing(f.n[0]!)).concat(changes);
  return asked.length > 0 && all.some((x) => touches(asked, x)) && !all.every((x) => covers(asked, x));
}

/** "1/3 of them are girls" answers a question about girls, not one about boys or about all of them. */
function otherPart(n: number[], after: (i: number) => string, question: string): boolean {
  const whole = named(n.length > 1 ? after(n[1]!) : "");
  const told = after(n.at(-1)!).replace(/^ of (the|these|them)\b/, "").trim().split(/\s+/).filter((w) => /^[a-z'-]+$/.test(w) && !FILLER.test(w)).map(single).filter((w) => !whole.includes(w));
  const inQuestion = question.split(/\s+/).map(single);
  if (/\b(that|this)\b/.test(question)) return false;
  return !told.every((w) => inQuestion.includes(w));
}

/** Two owners in the story and one in the question: "Tom has 8, Ana has 5. How many does Tom have?" is no sum. */
function otherOwner(facts: Told["facts"], statements: string[], question: string): boolean {
  const asked = /\b(?:do|does|did|will|would) (.+?) (?:have|get|cost|weigh|need|own|hold|spend|eat|buy|pay)\b/.exec(question)?.[1]?.split(/\s+/).map(single);
  if (!asked || (asked.length === 1 && /^(they|we|you)$/.test(asked[0]!))) return false;
  const owners = new Set<string>();
  const used = new Set(facts.flatMap((f) => f.n));
  for (const s of statements) for (const part of s.split(/(?<=#\d+#)/)) {
    const i = /#(\d+)#$/.exec(part)?.[1];
    if (i === undefined || !used.has(Number(i))) continue;
    const words = part.trim().split(/\s+/);
    const verb = words.findIndex((w) => VERB.test(w));
    const owner = verb > 0 ? words[verb - 1]! : "";
    if (owner && !PRONOUN.test(owner) && owner !== "there" && owner !== "and") owners.add(single(owner));
  }
  if (asked.length === 1 && PRONOUN.test(asked[0]!)) return owners.size > 1;
  return [...owners].some((o) => !asked.includes(o));
}
