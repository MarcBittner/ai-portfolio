// The word lists are deliberately blunt: a false alarm costs a person one look, a miss puts a medication error on a thank-you board.
/** Phones type a curly apostrophe. The lists below know only the straight one. */
export const straight = (s: string) => s.replace(/[‘’]/g, "'");

export const SAFETY =
  /\b(wrong|incorrect|expired|double) (pills?|tablets?|injections?|shots?|medicines?|medications?|meds?|doses?|drugs?|drip|iv|blood|patient|arm|leg|side)\b|\ballerg(y|ic)\b|\boverdos\w*|\b(i|he|she|we|they|mom|dad|mother|father|husband|wife) (also |almost |nearly )?(fell(?! asleep| in love)|slipped|was dropped|passed out|stopped breathing)\b|\b(neighbou?r|roommate|patient|person|else|man|woman)'s (pills?|tablets?|medicines?|medications?|meds?|dose|insulin)\b|\bdropped (me|him|her)\b|\b(grabbed|hit|hurt|pushed|slapped|threatened|touched) (me|my|him|her)\b(?! (heart|deeply|soul))|\bbruis\w+|\binfected\b|\bbleeding\b|\bcould(n't| not) breathe\b|\b(forgot|missed|skipped) (my |his |her |the )?(pills?|medicines?|medications?|meds?|dose|insulin)\b|\bkill (myself|himself|herself)\b/i;

export const CONCERN =
  /\b(nobody|no one|none of them) (\w+ )?(came|answered|helped|told|listened|cared|checked)\b|\b(waited|waiting|wait) (\w+ ){0,4}(minutes?|hours?|days?|forever|ages)\b|\b(rude|dirty|filthy|cold food|ignored|ignoring|dismissive|disrespectful|yelled|shouted|terrible|awful|horrible|worst|unprofessional|neglected|careless|lazy|disappoint\w*|upset|angry|complain\w*|mean to)\b|\bnever (came|answered|told|listened|checked|explained)\b/i;

export const PRAISE =
  /\b(thank\w*|grateful|gratitude|kind(?! of\b)|kindly|kindness|kindest|caring|wonderful|amazing|great|excellent|best|lovely|gentle|sweet|awesome|fantastic|incredible|outstanding|compassion\w*|comfort(ed|ing)?|laugh\w*|smil\w+|helpful|helped|angel|hero|heroes|love[ds]?|appreciate\w*|attentive|professional|cheerful|friendly|respectful|above and beyond|saved|caught it|caught the|sat with|held my hand|listened|took (the )?time)\b|\b(so|very|always|really|extremely|incredibly) patient\b/i;

const NOT = /(\b(not|never|no|hardly|barely|cannot)|n't) (\w+ ){0,2}$/i;
// "I will never forget her kindness", "I cannot thank her enough" and "could not have been more helpful" are praise.
const STILL = /\bnever forget (\w+ ){0,2}$|\b(can't|cannot|can not|couldn't|could not|can never) (ever |even |begin to |possibly )?((thank|appreciate|praise) (\w+ )?|have been (more |any )?)?$/i;

/** Praise that counts: "was not kind" does not, "will never forget her kindness" does. */
export function praise(said: string): { found: boolean; denied: boolean } {
  const text = straight(said);
  let found = false;
  let denied = false;
  for (const m of text.matchAll(new RegExp(PRAISE, "gi"))) {
    const before = text.slice(0, m.index);
    if (NOT.test(before) && !STILL.test(before)) denied = true;
    else found = true;
  }
  return { found, denied };
}

/** Words that turn a sentence with praise in it around. A person reads those. */
export const DOUBT =
  /\b(for nothing|unlike|wish(ed)?|if only|(should|could) have|forgot|forgets|supposed to|except|although|(better|kinder|nicer|friendlier) than|left (me|us) (alone|waiting|there)|pretend\w*|too (busy|late|rough|slow)|refused|blamed|lied)\b/i;

/** What may be left of a sentence for it to be a plain fact: a stay, a room, a date, a greeting. */
export const FACT =
  /\b(i|i'm|i've|we|am|was|were|been|have|my|our|name|is|it|this|in|on|at|the|a|of|to|from|until|for|and|room|bed|unit|ward|hospital|patient|stay|stayed|staying|arrived|left|went home|days?|nights?|weeks?|west|east|north|south|january|february|march|april|may|june|july|august|september|october|november|december|monday|tuesday|wednesday|thursday|friday|saturday|sunday|hello|hi|dear|regards|sincerely|signed|removed|\d+(st|nd|rd|th)?)\b/gi;

export const HEALTH =
  /\b(surger\w+|operation|bypass|cancer|tumou?r|chemo\w*|dialysis|stroke|heart attack|diabet\w+|insulin|biops\w+|miscarriage|pregnan\w+|birth|labou?r|hiv|depress\w+|anxiety|overdose|catheter|colonoscopy|transplant|pneumonia|covid|asthma|epilep\w+|fractur\w+|wound|injections?|tablets?|amputat\w+|infection|seizure\w*|dementia|hip|knee replacement|medications?|medicines?|pills?)\b/i;

export const TEAM = /\b(everyone|everybody|(whole|entire) (team|staff|floor|unit)|all (of )?(the )?(staff|nurses)|the (team|staff))\b/i;
export const RELATIVE = /\b(my|our) (\w+ )?(wife|husband|son|daughter|mother|father|mom|mum|dad|sister|brother|friend|partner|roommate|neighbou?r|family|visitor)\b/i;
export const PRONOUN = /\b(she|he|her|his|him|they|them)\b/i;
export const ROLES: [string, RegExp][] = [
  ["Physical therapist", /\b(physical therapist|physio\w*|PT)\b/],
  ["Nursing assistant", /\b(nursing assistant|nurse'?s aide|aide|CNA)\b/],
  ["Respiratory therapist", /\brespiratory therapist\b/i],
  ["Nurse", /\bnurses?\b/i],
];
export const NIGHT = /\b(night (shift|nurse)|night-time|at night|overnight|nights|during the night)\b/i;
export const DAYTIME = /\b(day (shift|nurse)|daytime|during the day|days nurse)\b/i;
/** Names that are also everyday words count as a name only with a capital letter. */
export const WORD_NAMES = new Set("will grace rose hope faith mark bill dawn april june august angel drew chase frank young white brown long king hunter summer miles rich gene penny ivy iris olive ruby pearl sage wade grant ward love best sweet gentle bliss".split(" "));
/** Words that often open a sentence. Another capital word there may be a name. */
export const OPENERS = new Set(
  ("A An All Always Although Am Amazing And Any Appreciate Are As At Awesome Because Been Before After Being Best Big Both But By Can Could Day Days Dear Did Do During Each Even Ever Every Everything Excellent Extremely Fantastic First For From Good Grateful Great Had Has Have Having Hello Here Hi How Huge I If In Incredible Is Just Kind Kindness Last Later Lovely Love Loved Many Me More Most Much Never New Next Night Nights No Not Nothing Now Nurses On Once One Only Or Other Outstanding Over Overall Physio Really So Some Someone Something Sometimes Special Still Such Super Sweet Than Then There These Those Though Through Today Tomorrow To Truly Two Until Very Was Were What Whatever When Whenever Where While Who Whole With Without Wonderful Would Yes Yesterday Respiratory Nursing Aide Aides Staff Entire").split(" "));
export const NOT_NAMES = new Set(
  ("I Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November December " +
    "Nurse Doctor Dr Mr Mrs Ms Miss Mom Dad Grandma Grandpa God Lord Christmas Easter English Spanish American Room West East North South The And But He She They We It You My Our Your His Her Their This That " +
    "Thank Thanks Please Also Everyone Everybody Nobody ICU ER PT CNA Physical Therapist Assistant Hospital Unit Floor Team").split(" "),
);
