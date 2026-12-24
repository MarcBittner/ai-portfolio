export type Level = "clear" | "disclaimer" | "review" | "stop";
export interface ClaimCheck { level: Level; found: string[]; say: string }

const CONDITION = /\b(pre-?diabet\w*|diabet\w*|type (?:2|two)|cancers?|tumou?rs?|alzheimer'?s?|dementia|arthritis|hypertension|high blood pressure|high cholesterol|heart disease|heart attacks?|strokes?|fatty liver|cirrhosis|insulin resistan\w*|depression|anxiety|insomnia|covid(?:-19)?|flu|kidney disease|kidney stones?|gout|osteoporosis|migraines?|asthma|ibs|neuropathy|adhd|eczema|psoriasis|infections?|hypothyroid\w*|pcos|sleep apnea|anemia)\b/gi;
const MARKER = /\b(?:lower|reduc|drop|cut|decreas|normali[sz]|fix|bring\w* down|control|revers)\w*\s+(?:\w+\s+){0,2}?(?:blood sugar|blood pressure|cholesterol|a1c|triglycerides|inflammation|glucose)\b/gi;
const DRUG = /\b(?:instead of|alternative to|replac\w*|better than|stop taking|works? like)\s+(?:\w+\s+){0,2}?(?:ozempic|wegovy|mounjaro|metformin|statins?|insulin|antidepressants?|blood thinners?|medication|medicines?|drugs?|prescriptions?)\b/gi;
const PROMISE = /\b(?:guarantee\w*|miracle|overnight|instant(?:ly)?|(?:clinically|scientifically) proven|proven to|doctor[- ]approved|no side effects)\b|\b100%\s+(?:effective|safe)/gi;
const FUNCTION = /\b(?:supports?|supporting|maintains?|promotes?|helps? maintain|contributes? to)\b/i;
const BOILERPLATE = /[^.]*\bnot intended to diagnose\b[^.]*\.?|[^.]*\bnot been evaluated by the food and drug administration\b[^.]*\.?/gi;

const hits = (text: string, re: RegExp) => [...text.matchAll(re)].map((m) => m[0].toLowerCase());

/** `product` is true for shop pages and for articles that link to a product: the same words are then selling something. */
export function checkClaims(raw: string, product: boolean): ClaimCheck {
  const text = raw.replace(BOILERPLATE, " ").replace(/’/g, "'").trim();
  if (!text) return { level: "review", found: [], say: "No wording given yet, so a reviewer has to read the draft" };
  const drug = hits(text, DRUG), condition = hits(text, CONDITION), marker = hits(text, MARKER), promise = hits(text, PROMISE);
  const found = [...new Set([...drug, ...condition, ...marker, ...promise])];
  if (drug.length) return { level: "stop", found, say: "Tells people to replace a medicine" };
  if (product && condition.length) return { level: "stop", found, say: "Names a condition next to a product, which reads as a disease claim" };
  if (product && marker.length) return { level: "stop", found, say: "Promises to change a medical measure, which reads as a disease claim" };
  if (product && promise.length) return { level: "stop", found, say: "Promises a result that nobody can back up" };
  if (found.length) return { level: "review", found, say: "Health advice about a condition: needs a medical reviewer before it is written" };
  if (product && FUNCTION.test(text)) return { level: "disclaimer", found: [], say: "Structure and function wording: allowed with the standard disclaimer and evidence on file" };
  return { level: "clear", found: [], say: "Nothing found that the claims team must see" };
}

const SAFE: [RegExp, string][] = [
  [/diabet|insulin|blood sugar|glucose|a1c|type 2|ozempic|metformin/i, "supports healthy blood sugar already in the normal range"],
  [/liver|cirrhosis/i, "supports healthy liver function"],
  [/hypertension|blood pressure/i, "supports healthy blood pressure already in the normal range"],
  [/heart|cholesterol|triglycerides|statin/i, "supports normal heart function"],
  [/arthritis|gout|joint/i, "supports flexible joints"],
  [/insomnia|sleep/i, "supports restful sleep"],
  [/osteoporosis|bone/i, "supports strong bones"],
  [/flu|covid|infection|immun/i, "supports normal immune function"],
  [/alzheimer|dementia|memory/i, "supports normal memory"],
];

/** The words before the first problem, which name what the page is about. */
export function subjectOf(text: string): string {
  const starts = [CONDITION, MARKER, DRUG, PROMISE, /\b(?:cures?|treats?|treat|prevents?|heals?|reverses?|eliminates?|fights?|stops?|beats?|relieves?|remedy|get rid)\b/gi]
    .flatMap((re) => [...text.matchAll(re)].map((m) => m.index));
  const cut = starts.length ? text.slice(0, Math.min(...starts)) : text;
  return cut.replace(/[\s:,.-]+$/, "").replace(/(?:\s+|^)(?:that|to|for|which|can|will|helps?|the|a|an|natural|take|this|and|how|is|your|signs|of|early|with|best)(?=\s*$)/gi, "")
    .replace(/(?:\s+|^)(?:that|to|for|which|can|will|helps?|the|a|an|natural|take|this|and|how|with|best)$/i, "").trim();
}

export function saferWording(text: string, product: boolean): string {
  const subject = subjectOf(text);
  if (!product) return `${subject || "This topic"}: what the evidence shows and when to ask a doctor`;
  const says = SAFE.find(([re]) => re.test(text))?.[1] ?? "supports general wellness";
  return subject ? `${subject}: ${says}` : `This supplement ${says}`;
}

/** Empty when the wording may be used, else the reason it may not. */
export function acceptModelWording(answer: string, was: string, product: boolean): string {
  const text = answer.trim();
  if (!text) return "The model gave no wording";
  if (text.length > 110 || text.includes("\n")) return "The model wording is too long for a headline";
  const level = checkClaims(text, product).level;
  if (level === "stop") return "The model wording failed the same claims check";
  const subject = subjectOf(was).split(/\s+/)[0]?.toLowerCase();
  if (subject && !text.toLowerCase().includes(subject)) return "The model wording lost the subject of the page";
  return "";
}
