import { PRODUCT } from "./offer.ts";

export const HEADLINE_MAX = 40;
export const TEXT_MAX = 125;

export interface Problem { rule: string; found: string; why: string }

const RULES: { rule: string; re: RegExp; why: string }[] = [
  { rule: "Health claim", re: /\b(cures?|treats?|heals?|prevents?|reverses?|insomnia|anxiety|depression)\b/i, why: "A supplement ad may not say it treats or prevents a condition." },
  { rule: "Promised result", re: /\b(guaranteed (sleep|results?)|fall asleep (instantly|in \d+)|works every time|never wake)\b/i, why: "No result can be promised. Only the money-back guarantee is on file." },
  { rule: "Unproven authority", re: /\b(doctors?|clinically|scientifically|proven|fda)\b/i, why: "No study or endorsement is on the product sheet." },
  { rule: "Personal attribute", re: /\b(are you|do you have|your (insomnia|anxiety|condition|age|weight))\b/i, why: "Ad platforms reject copy that states or asks about the reader's condition." },
];

const ALLOWED_NUMBERS = new Set(
  [PRODUCT.servings, PRODUCT.magnesiumMg, PRODUCT.guaranteeDays, PRODUCT.discountPct, 0].map(String),
);

export function check(headline: string, text: string): Problem[] {
  const all = `${headline} ${text}`;
  const problems: Problem[] = [];
  for (const { rule, re, why } of RULES) {
    const hit = all.match(re);
    if (hit) problems.push({ rule, found: hit[0], why });
  }
  for (const n of all.match(/\d+(\.\d+)?/g) ?? []) {
    if (!ALLOWED_NUMBERS.has(n)) problems.push({ rule: "Number not on file", found: n, why: "Every number must come from the product sheet." });
  }
  for (const m of all.matchAll(/(\d+)\s*% off/gi)) {
    if (Number(m[1]) !== PRODUCT.discountPct) problems.push({ rule: "Wrong discount", found: m[0], why: `Checkout applies ${PRODUCT.discountPct}% off.` });
  }
  if (headline.length > HEADLINE_MAX) problems.push({ rule: "Headline too long", found: `${headline.length} characters`, why: `The limit is ${HEADLINE_MAX}.` });
  if (text.length > TEXT_MAX) problems.push({ rule: "Text too long", found: `${text.length} characters`, why: `The limit is ${TEXT_MAX}.` });
  return problems;
}
