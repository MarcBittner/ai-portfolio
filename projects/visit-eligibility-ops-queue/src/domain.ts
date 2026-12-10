export type PayerResponse = {
  active: boolean;
  nutritionCovered: boolean;
  visitsUsed: number;
  visitLimit: number | null;
  referralOnFile: boolean;
  priorAuthOnFile: boolean;
  note: string;
};

export type NoteReading = {
  referralRequired: boolean;
  priorAuthRequired: boolean;
  visitLimit: number | null;
  quotes: { referral?: string; priorAuth?: string; visitLimit?: string };
};

export const MAX_ATTEMPTS = 4;

/** Exponential backoff with up to 25% jitter. A payer's Retry-After wins when it is longer. */
export function backoffMs(attempt: number, retryAfterMs = 0, random = Math.random, baseMs = 1000): number {
  const exp = Math.min(baseMs * 2 ** (attempt - 1), 30_000);
  return Math.max(retryAfterMs, Math.round(exp * (1 + random() * 0.25)));
}

const WORDS: Record<string, number> = {
  one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, twelve: 12, twenty: 20,
};

const sentences = (note: string) => note.split(/(?<=[.;])\s+/).map((s) => s.trim()).filter(Boolean);

function requirement(note: string, term: RegExp): string | undefined {
  return sentences(note).find((s) => {
    if (!term.test(s)) return false;
    return !/\b(no|not|without|waived)\b[^.;]{0,40}\b(referral|authorization|auth)\b/i.test(s)
      && !/\b(referral|authorization|auth)\b[^.;]{0,30}\b(not (required|needed)|waived)\b/i.test(s);
  });
}

function limitIn(sentence: string): number | null {
  const m = sentence.match(
    /\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty)\b(?:\s+[a-z-]+){0,3}?\s+(?:visits|sessions|hours)\b/i,
  );
  if (!m || !/\b(per|each|a|calendar|plan|annual|annually|limit|limited|max|maximum|up to)\b/i.test(sentence)) return null;
  const raw = m[1].toLowerCase();
  return WORDS[raw] ?? Number(raw);
}

export function readNoteByRules(note: string): NoteReading {
  const referral = requirement(note, /\breferral\b/i);
  const priorAuth = requirement(note, /\b(prior auth(orization)?|pre-?authorization)\b/i);
  const limitSentence = sentences(note).find((s) => limitIn(s) !== null);
  return {
    referralRequired: Boolean(referral),
    priorAuthRequired: Boolean(priorAuth),
    visitLimit: limitSentence ? limitIn(limitSentence) : null,
    quotes: { referral, priorAuth, visitLimit: limitSentence },
  };
}

/** A model claim survives only if its quote is really in the note and, for a number, the quote states it. */
export function validateModelReading(note: string, raw: unknown): { reading: NoteReading; rejected: string[] } {
  const o = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const rejected: string[] = [];
  const norm = (s: string) => s.toLowerCase().replace(/\s+/g, " ").replace(/[.;"]+$/g, "").trim();
  const quoted = (key: string): string | undefined => {
    const q = o[key];
    return typeof q === "string" && norm(q).length >= 8 && norm(note).includes(norm(q)) ? q : undefined;
  };
  const flag = (name: string, quoteKey: string): string | undefined => {
    if (o[name] !== true) return undefined;
    const q = quoted(quoteKey);
    if (!q) rejected.push(`${name}: quote is not in the payer note`);
    return q;
  };
  const referral = flag("referralRequired", "referralQuote");
  const priorAuth = flag("priorAuthRequired", "priorAuthQuote");
  let visitLimit: number | null = null;
  let limitQuote: string | undefined;
  if (typeof o.visitLimit === "number") {
    limitQuote = quoted("visitLimitQuote");
    const stated = limitQuote
      ? new RegExp(`\\b(${o.visitLimit}|${Object.keys(WORDS).find((w) => WORDS[w] === o.visitLimit) ?? o.visitLimit})\\b`, "i")
      : null;
    if (limitQuote && stated?.test(limitQuote)) visitLimit = o.visitLimit;
    else {
      rejected.push("visitLimit: the quoted text does not state that number");
      limitQuote = undefined;
    }
  }
  return {
    reading: {
      referralRequired: Boolean(referral),
      priorAuthRequired: Boolean(priorAuth),
      visitLimit,
      quotes: { referral, priorAuth, visitLimit: limitQuote },
    },
    rejected,
  };
}

/** Code decides: an empty list means the visit is cleared, anything else goes to a person. */
export function reviewReasons(r: PayerResponse, note: NoteReading = readNoteByRules(r.note)): string[] {
  const reasons: string[] = [];
  if (!r.active) reasons.push("Coverage is not active");
  if (!r.nutritionCovered) reasons.push("Nutrition counseling is not a covered benefit");
  if (note.referralRequired && !r.referralOnFile) reasons.push("Referral required, none on file");
  if (note.priorAuthRequired && !r.priorAuthOnFile) reasons.push("Prior authorization required, none on file");
  const limits = [r.visitLimit, note.visitLimit].filter((n): n is number => n !== null);
  if (limits.length === 2 && limits[0] !== limits[1]) {
    reasons.push(`Visit limit conflicts: payer field says ${limits[0]}, note says ${limits[1]}`);
  }
  if (limits.length && r.visitsUsed >= Math.min(...limits)) {
    reasons.push(`Visit limit reached (${r.visitsUsed} of ${Math.min(...limits)} used)`);
  }
  return reasons;
}
