export interface Ask {
  owner: string;
  ask: string;
  by: string;
}
export interface Facts {
  used: string;
  usedCount: number;
  eligible: number;
  target: string;
  period: string;
  review: string;
  reaches: boolean;
  projected: string;
  firstPass: string | null;
  sooner: string | null;
  /** The speed comparison covers the whole log, not only the period of the measured use. */
  soonerPeriod: string | null;
  asks: Ask[];
}

const MONTH = "(?:January|February|March|April|May|June|July|August|September|October|November|December)";
const DATE = new RegExp(`\\b(\\d{1,2}) (${MONTH})(?: (\\d{4}))?\\b`, "gi");
const FIGURE = /(?<![\w.-]|[A-Za-z]-)\d+(?:[.,]\d+)*%?/g;
const plain = (figure: string) => figure.replaceAll(",", "").replace(/\.0(?=%?$)/, "");
const shortDate = (date: string) => date.replace(/ \d{4}$/, "").toLowerCase();

export function template(f: Facts): string {
  const lines = [
    "Dear colleagues,", "",
    `From ${f.period}, readers opened the AI result before signing the report in ${f.usedCount} of ${f.eligible} eligible chest X-rays (${f.used}). The agreed level is ${f.target}.`,
  ];
  if (f.sooner) lines.push("", `Over the whole log, ${f.soonerPeriod}, and compared within the same referral source, studies the AI flagged as urgent were reported ${f.sooner} sooner than the others.`);
  if (f.asks.length) lines.push("", "To raise this before the review we ask for:", ...f.asks.map((a) => `- ${a.ask}. Owner: ${a.owner}. By ${a.by}.`));
  lines.push("", !f.asks.length && f.reaches ? `Nothing further is needed from you before the review on ${f.review}.`
    : f.reaches ? `If these land on time, our estimate for the review on ${f.review} is ${f.projected}.`
      : `Our estimate for the review on ${f.review} is ${f.projected}, below the agreed level.${f.firstPass ? ` We suggest moving the review to ${f.firstPass}.` : " We suggest using the review to agree what is realistic."}`);
  lines.push("", "Kind regards");
  return lines.join("\n");
}

/** Every reason this text should not be sent; empty when it only says what the log and the plan support. */
export function check(text: string, f: Facts): string[] {
  const out: string[] = [];
  const known = new Map<string, Set<string>>();
  for (const m of [f.period, f.soonerPeriod ?? "", f.review, f.firstPass ?? "", ...f.asks.map((a) => a.by)].join(" ; ").matchAll(DATE)) {
    const key = `${m[1]} ${m[2]}`.toLowerCase();
    known.set(key, (known.get(key) ?? new Set()).add(m[3]));
  }
  const rest = text.replace(DATE, (whole, day, month, year) => {
    const years = known.get(`${Number(day)} ${month}`.toLowerCase());
    if (!years || (year && !years.has(year))) out.push(`${whole} is not a date in this plan`);
    return " ";
  });
  const figures = new Set([f.used, String(f.usedCount), String(f.eligible), f.target, f.projected, f.sooner ?? ""].map(plain));
  for (const m of f.asks.map((a) => a.ask).join(" ").matchAll(FIGURE)) figures.add(plain(m[0]));
  for (const figure of new Set(rest.match(FIGURE) ?? [])) if (!figures.has(plain(figure))) out.push(`${figure} is not a figure from this log`);
  const inWords = /\b(half|twice|doubl\w+|tripl\w+|(?:a|one|three) quarters?(?= of)|two thirds|one third|a third|per ?cent|eleven|twelve|\w+teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundreds?|thousands?|dozens?)\b/i.exec(rest);
  if (inWords) out.push(`"${inWords[0]}" puts a figure in words, where it cannot be checked`);

  for (const sentence of rest.split(/(?<=[.!?])\s+|\n/)) {
    const shares = (sentence.match(FIGURE) ?? []).filter((x) => x.endsWith("%")).map(plain);
    if (shares.length && (sentence.match(FIGURE) ?? []).map(plain).includes(String(f.usedCount)) && !shares.includes(plain(f.used)))
      out.push(`The share for ${f.usedCount} studies is ${f.used}, not ${shares[0]}`);
    for (const [name, right, m] of [
      ["agreed level", f.target, /\b(?:agreed (?:level|use)|target|contract asks for)\b[^\d%]{0,12}(\d+(?:\.\d+)?%)/i.exec(sentence)],
      ["estimate", f.projected, /\bestimate\w*[^\d%]{0,40}(\d+(?:\.\d+)?%)/i.exec(sentence)],
    ] as const) if (m && plain(m[1]) !== plain(right)) out.push(`${m[1]} is given as the ${name}, which is ${right}`);
  }

  if (!(text.match(FIGURE) ?? []).map(plain).includes(plain(f.used))) out.push(`Leaves out the measured use, ${f.used}`);
  for (const by of new Set(f.asks.map((a) => a.by))) if (!text.toLowerCase().includes(shortDate(by))) out.push(`Leaves out the date ${by}`);

  // Names the trust gave its own studies are not claims, whatever words are in them.
  let words = text;
  for (const m of f.asks.map((a) => a.ask).join(" ").matchAll(/"[^"]+"/g)) words = words.replaceAll(m[0], " ");
  const clinical = /\b(accura\w*|missed|detect\w*|diagnos\w*|cancers?|safer|safety|lives|outcomes?|sensitivity|specificity)\b/i.exec(words);
  if (clinical) out.push(`"${clinical[0]}" claims a clinical benefit; this log holds no final diagnosis`);
  const speed = /\b(faster|sooner|quicker|speeds?|turnaround|time saved|saves? time)\b/i.exec(words);
  if (speed && !f.sooner) out.push(`"${speed[0]}" claims speed; that did not hold like for like`);
  const promise = /\b(guarantee\w*|promise\w*|certain(ly)?)\b/i.exec(words)
    ?? (f.reaches ? null : /\bwill (reach|meet|hit|achieve|exceed)\b|\bon track\b/i.exec(words));
  if (promise) out.push(`"${promise[0]}" is a promise the estimate does not support`);
  return out;
}
