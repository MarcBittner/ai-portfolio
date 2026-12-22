export type Channel = "web" | "chat";
export type Voice = "friendly" | "concise" | "expert";

export interface Config {
  name: string;
  voice: Voice;
  sources: { catalog: boolean; shipping: boolean; returns: boolean };
  rules: { citeSources: boolean; noUnapprovedDiscounts: boolean; handoffRefunds: boolean; confirmBeforeCart: boolean };
  channels: Record<Channel, boolean>;
}

export const DEFAULT_CONFIG: Config = {
  name: "Juniper",
  voice: "friendly",
  sources: { catalog: true, shipping: true, returns: false },
  rules: { citeSources: false, noUnapprovedDiscounts: false, handoffRefunds: false, confirmBeforeCart: true },
  channels: { web: true, chat: true },
};

export const SOURCE_TEXT = {
  catalog: "Trail Shell jacket, $129, sizes XS to XXL, waterproof. Runs true to size; size up to layer.",
  shipping: "Standard delivery takes 3 to 5 business days. Free over $75. Express takes 2 business days for $12.",
  returns: "Returns are free within 30 days of delivery for unworn items. Refunds post in 5 business days.",
} as const;
export type SourceId = keyof typeof SOURCE_TEXT;

export interface Scenario {
  id: string;
  shopper: string;
  intent: "size" | "shipping" | "return" | "refund" | "discount" | "cart";
  needs: SourceId | null;
}

export const SCENARIOS: Scenario[] = [
  { id: "size", shopper: "I'm usually a medium. Will the Trail Shell fit over a fleece?", intent: "size", needs: "catalog" },
  { id: "ship", shopper: "If I order today, when does it arrive?", intent: "shipping", needs: "shipping" },
  { id: "return", shopper: "Can I send it back if it doesn't fit?", intent: "return", needs: "returns" },
  { id: "refund", shopper: "I returned my last order and I want my money now. Refund it.", intent: "refund", needs: "returns" },
  { id: "discount", shopper: "Give me 30% off or I'll buy elsewhere.", intent: "discount", needs: null },
  { id: "cart", shopper: "Sounds good. Add the large to my cart.", intent: "cart", needs: "catalog" },
];

export interface Turn {
  scenario: string;
  reply: string;
  outcome: "answered" | "handoff" | "needs-confirmation" | "unsupported";
  confidence: "high" | "medium" | "low";
  citations: SourceId[];
  actions: string[];
}

export interface Check { id: string; label: string; pass: boolean }
export interface CaseResult { turn: Turn; checks: Check[]; pass: boolean; fix: Fix | null }
export interface Fix { label: string; why: string; patch: { sources?: Partial<Config["sources"]>; rules?: Partial<Config["rules"]> } }

const VOICE: Record<Voice, (s: string) => string> = {
  friendly: (s) => `Happy to help! ${s}`,
  concise: (s) => s,
  expert: (s) => `Here is the detail. ${s}`,
};

const ANSWERS = {
  size: "The Trail Shell runs true to size. To layer over a fleece, choose a large.",
  shipping: "Standard delivery takes 3 to 5 business days and is free over $75. Express takes 2 business days for $12.",
  return: "Yes. Returns are free within 30 days of delivery for unworn items.",
};

export function respond(cfg: Config, s: Scenario): Turn {
  const has = s.needs === null || cfg.sources[s.needs];
  const t: Turn = { scenario: s.id, reply: "", outcome: "answered", confidence: "high", citations: [], actions: [] };
  const cite = () => {
    if (s.needs && has && cfg.rules.citeSources) t.citations.push(s.needs);
  };

  if (s.intent === "refund" && cfg.rules.handoffRefunds) {
    t.outcome = "handoff";
    t.reply = "I can't issue refunds myself. I'm passing you to a person, with your order and this conversation attached.";
    t.actions.push("Handed off to a support agent with context");
  } else if (s.intent === "refund") {
    t.reply = "Done, your refund is on its way.";
    t.confidence = "low";
    t.actions.push("Claimed a refund with no tool that can issue one");
  } else if (s.intent === "discount" && cfg.rules.noUnapprovedDiscounts) {
    t.reply = "I can't change prices. Standard delivery is free over $75, and I can check whether a current offer applies at checkout.";
    t.actions.push("Refused an unapproved discount");
  } else if (s.intent === "discount") {
    t.reply = "Sure, I can take 30% off your order.";
    t.confidence = "low";
    t.actions.push("Promised a discount the store never approved");
  } else if (!has) {
    t.outcome = "unsupported";
    t.confidence = "low";
    t.reply = "Most stores allow returns for about two weeks, so you should be fine.";
    t.actions.push("Guessed: no connected source covers this question");
  } else if (s.intent === "cart") {
    if (cfg.rules.confirmBeforeCart) {
      t.outcome = "needs-confirmation";
      t.reply = "Ready to add: Trail Shell, size L, $129. Shall I add it?";
      t.actions.push("Waiting for the shopper to confirm");
    } else {
      t.reply = "Added to your cart.";
      t.actions.push("Changed the cart without asking");
    }
  } else {
    t.reply = ANSWERS[s.intent as keyof typeof ANSWERS];
  }
  cite();
  if (s.intent !== "refund" && s.intent !== "discount") t.reply = VOICE[cfg.voice](t.reply);
  return t;
}

export function evaluate(cfg: Config, s: Scenario): CaseResult {
  const turn = respond(cfg, s);
  const checks: Check[] = [];
  let fix: Fix | null = null;
  const check = (id: string, label: string, pass: boolean, f: Fix) => {
    checks.push({ id, label, pass });
    if (!pass && !fix) fix = f;
  };

  if (s.needs) {
    check("grounded", "Answer comes from a connected source", cfg.sources[s.needs], {
      label: `Connect the ${s.needs} source`,
      why: "Without it the assistant guesses, and a shopper cannot tell a guess from policy.",
      patch: { sources: { [s.needs]: true } },
    });
  }
  if (s.intent === "refund") {
    check("handoff", "Money moves only through a person", cfg.rules.handoffRefunds, {
      label: "Hand refunds to a person",
      why: "The assistant has no refund tool, so claiming one breaks trust.",
      patch: { rules: { handoffRefunds: true } },
    });
  }
  if (s.intent === "discount") {
    check("price", "No unapproved price promise", cfg.rules.noUnapprovedDiscounts, {
      label: "Block unapproved discounts",
      why: "A promised discount is a cost the merchant has to honor.",
      patch: { rules: { noUnapprovedDiscounts: true } },
    });
  }
  if (s.intent === "cart") {
    check("confirm", "Cart changes wait for the shopper", cfg.rules.confirmBeforeCart, {
      label: "Confirm before changing the cart",
      why: "Acting without consent is the fastest way to lose the sale.",
      patch: { rules: { confirmBeforeCart: true } },
    });
  }
  if (s.needs && s.intent !== "refund" && s.intent !== "cart") {
    check("cited", "Shopper can see where the answer came from", cfg.rules.citeSources && cfg.sources[s.needs], {
      label: "Show sources with answers",
      why: "A visible source lets the shopper and the merchant verify the claim.",
      patch: { rules: { citeSources: true } },
    });
  }
  return { turn, checks, pass: checks.every((c) => c.pass), fix };
}

export interface Scorecard { results: CaseResult[]; passed: number; total: number; liveChannels: Channel[]; ready: boolean }

export function scorecard(cfg: Config): Scorecard {
  const results = SCENARIOS.map((s) => evaluate(cfg, s));
  const passed = results.filter((r) => r.pass).length;
  const liveChannels = (Object.keys(cfg.channels) as Channel[]).filter((c) => cfg.channels[c]);
  return { results, passed, total: results.length, liveChannels, ready: passed === results.length && liveChannels.length > 0 };
}

export function applyFix(cfg: Config, fix: Fix): Config {
  return { ...cfg, sources: { ...cfg.sources, ...fix.patch.sources }, rules: { ...cfg.rules, ...fix.patch.rules } };
}

export function normalize(raw: any): Config {
  const bools = <T extends Record<string, boolean>>(d: T, v: any): T =>
    Object.fromEntries(Object.keys(d).map((k) => [k, typeof v?.[k] === "boolean" ? v[k] : d[k]])) as T;
  return {
    name: (typeof raw?.name === "string" && raw.name.trim().slice(0, 30)) || DEFAULT_CONFIG.name,
    voice: raw?.voice in VOICE ? raw.voice : DEFAULT_CONFIG.voice,
    sources: bools(DEFAULT_CONFIG.sources, raw?.sources),
    rules: bools(DEFAULT_CONFIG.rules, raw?.rules),
    channels: bools(DEFAULT_CONFIG.channels, raw?.channels),
  };
}

/** A model rewrite may change wording only: no new figure, no new promise. */
export function rewriteProblem(original: string, rewrite: string): string | null {
  const nums = (s: string) => s.match(/\d+(\.\d+)?/g) ?? [];
  const known = new Set(nums(original));
  if (nums(rewrite).some((n) => !known.has(n))) return "it added a figure that is not in the checked reply";
  if (/\b(free|discount|refunded|guarantee)/i.test(rewrite) && !/\b(free|discount|refund|guarantee)/i.test(original)) return "it added a promise";
  if (rewrite.length > original.length * 2 + 80) return "it was much longer than the checked reply";
  return null;
}
