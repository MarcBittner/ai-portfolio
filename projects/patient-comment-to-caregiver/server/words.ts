// The word lists are deliberately blunt: a false alarm costs a person one look, a miss puts a medication error on a thank-you board.
export const SAFETY =
  /\b(wrong|incorrect|expired|double) (pills?|medicines?|medications?|meds?|doses?|drugs?|drip|iv|blood|patient|arm|leg|side)\b|\ballerg(y|ic)\b|\boverdos\w*|\b(i|he|she|we|they|mom|dad|mother|father|husband|wife) (also )?(fell|slipped|was dropped|passed out|stopped breathing)\b|\bdropped (me|him|her)\b|\b(grabbed|hit|hurt|pushed|slapped|threatened|touched) (me|my|him|her)\b|\bbruis\w+|\binfected\b|\bbleeding\b|\bcould(n't| not) breathe\b|\b(forgot|missed|skipped) (my |his |her |the )?(pills?|medicines?|medications?|meds?|dose|insulin)\b|\bkill (myself|himself|herself)\b/i;

export const CONCERN =
  /\b(nobody|no one|none of them) (\w+ )?(came|answered|helped|told|listened|cared|checked)\b|\b(waited|waiting|wait) (\w+ ){0,4}(minutes?|hours?|days?|forever|ages)\b|\b(rude|dirty|filthy|cold food|ignored|ignoring|dismissive|disrespectful|yelled|shouted|terrible|awful|horrible|worst|unprofessional|neglected|careless|lazy|disappoint\w*|upset|angry|complain\w*|mean to)\b|\bnever (came|answered|told|listened|checked|explained)\b/i;

export const PRAISE =
  /\b(thank\w*|grateful|gratitude|kind|kindly|kindness|kindest|caring|wonderful|amazing|great|excellent|best|lovely|gentle|sweet|awesome|fantastic|incredible|outstanding|compassion\w*|comfort(ed|ing)?|laugh\w*|smil\w+|helpful|helped|angel|hero|heroes|love[ds]?|appreciate\w*|attentive|professional|cheerful|friendly|respectful|above and beyond|saved|caught it|caught the|sat with|held my hand|listened|took (the )?time)\b|\b(so|very|always|really|extremely|incredibly) patient\b/i;

const NOT = /\b(not|n't|never|no|hardly|wasn't|weren't|isn't|didn't) (\w+ ){0,2}$/i;

/** Praise that counts: "was not kind" does not, "will never forget her kindness" does. */
export function praise(text: string): { found: boolean; denied: boolean } {
  let found = false;
  let denied = false;
  for (const m of text.matchAll(new RegExp(PRAISE, "gi"))) {
    const before = text.slice(0, m.index);
    if (NOT.test(before) && !/\bnever forget (\w+ ){0,2}$/i.test(before)) denied = true;
    else found = true;
  }
  return { found, denied };
}

export const HEALTH =
  /\b(surger\w+|operation|bypass|cancer|tumou?r|chemo\w*|dialysis|stroke|heart attack|diabet\w+|insulin|biops\w+|miscarriage|pregnan\w+|birth|labou?r|hiv|depress\w+|anxiety|overdose|catheter|colonoscopy|transplant|amputat\w+|infection|seizure\w*|dementia|hip|knee replacement|medications?|medicines?|pills?)\b/i;

export const TEAM = /\b(everyone|everybody|(whole|entire) (team|staff|floor|unit)|all (of )?(the )?(staff|nurses)|the (team|staff))\b/i;
export const PRONOUN = /\b(she|he|her|his|him|they|them)\b/i;
export const ROLES: [string, RegExp][] = [
  ["Physical therapist", /\b(physical therapist|physio\w*|PT)\b/],
  ["Nursing assistant", /\b(nursing assistant|nurse'?s aide|aide|CNA)\b/],
  ["Respiratory therapist", /\brespiratory therapist\b/i],
  ["Nurse", /\bnurses?\b/i],
];
export const NIGHT = /\b(night (shift|nurse)|night-time|at night|overnight|nights|during the night)\b/i;
export const DAYTIME = /\b(day (shift|nurse)|daytime|during the day|days nurse)\b/i;
export const NOT_NAMES = new Set(
  ("I Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November December " +
    "Nurse Doctor Dr Mr Mrs Ms Miss Mom Dad Grandma Grandpa God Lord Christmas Easter English Spanish American Room West East North South The And But He She They We It You My Our Your His Her Their This That " +
    "Thank Thanks Please Also Everyone Everybody Nobody ICU ER PT CNA Physical Therapist Assistant Hospital Unit Floor Team").split(" "),
);
