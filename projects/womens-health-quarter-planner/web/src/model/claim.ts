import type { Launch } from "./types";

export type Reading = { tier: "wellness" | "medical"; words: string[]; why: string };

const CONDITION =
  /\b(perimenopaus\w*|menopaus\w*|pcos|polycystic\w*|endometriosis|pre-?eclampsia|an(?:a)?emia|thyroid|infertil\w*|miscarriage|gestational diabetes|diabetes|hypertension|depression|mastitis|fibroids?|cancer|infections?|hot flash\w*|disorders?|diseases?|pmdd|osteoporosis)\b/i;
const FINDS_OR_TREATS =
  /\b(detect\w*|diagnos\w*|screen(?:s|ing)?|identif\w*|treat(?:s|ing|ment)?|cur(?:e|es|ing)|prevent\w*|predict\w*|test(?:s|ing)? for|tells? you if you have|know if you have|find out if you have|reliev\w*|manag(?:e|es|ing))\b/i;
const NOT_PREGNANT = /\b(?:not|never|without|n't)\s+(?:get|getting|become|becoming|be|being)\s+pregnant\b/i;
const CONTRACEPTIVE =
  /\b(?:avoid\w*|prevent\w*)\s+(?:an?\s+|unplanned\s+|unwanted\s+)*pregnan\w*|\b(?:as|natural|replaces?)\s+(?:\w+\s+)?(?:birth control|contracepti\w+)|\bsafe days\b/i;
// "Not intended to diagnose..." takes a claim back; "not only" does not.
const DISCLAIMER = /\b(?:not|never|cannot|n't)\b(?!\s+(?:only|just))[^.,;:!?]*/gi;

export function readClaim(text: string): Reading {
  const medical = (words: string[], why: string): Reading => ({ tier: "medical", words: words.map((w) => w.toLowerCase()), why });
  const flat = text.replace(/[’‘]/g, "'").replace(/\s+/g, " ");
  const early = flat.match(NOT_PREGNANT);
  if (early) return medical([early[0]], "It promises to avoid pregnancy, which makes it contraception.");
  const claimed = flat.replace(DISCLAIMER, " ");
  const contra = claimed.match(CONTRACEPTIVE);
  if (contra) return medical([contra[0]], "It promises to avoid pregnancy, which makes it contraception.");
  for (const sentence of claimed.split(/[.!?]/)) {
    const verb = sentence.match(FINDS_OR_TREATS);
    const condition = sentence.match(CONDITION);
    if (verb && condition) return medical([verb[0], condition[0]], "It says the app finds, predicts or treats a health condition.");
  }
  return { tier: "wellness", words: [], why: "It describes what the member sees and does not say the app finds or treats a condition." };
}

export function readLaunch(l: Launch): Reading {
  if (l.ruling) return { tier: l.ruling, words: [], why: `Regulatory ruled that this wording is ${l.ruling}.` };
  return readClaim(l.claim);
}
