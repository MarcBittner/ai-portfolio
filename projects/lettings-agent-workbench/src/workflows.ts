import type { Property } from "./data.ts";
import type { Fields, Spec } from "./reader.ts";

export interface Action {
  tool: string;
  summary: string;
}
export interface Workflow {
  id: string;
  title: string;
  spec: Spec;
  // A hard stop that runs before any model: returns why a person must take it now.
  escalate(message: string): string | undefined;
  // Deterministic software decides. `review` names why a person has to approve.
  decide(fields: Fields, property: Property, message: string): { outcome: string; action: Action; review?: string };
  outcomes: string[];
  samples: { property: string; message: string }[];
}

const has = (m: string, re: RegExp) => re.test(m.toLowerCase());

const repairs: Workflow = {
  id: "repair-triage",
  title: "Repair triage",
  spec: {
    instruction: "Classify a tenant's repair message.",
    fields: { trade: ["plumbing", "electrical", "heating", "locks", "other"], urgency: ["emergency", "urgent", "routine"] },
    offline(m) {
      const trade = has(m, /leak|tap|drain|toilet|water|pipe/) ? "plumbing"
        : has(m, /boiler|heating|radiator|hot water/) ? "heating"
        : has(m, /socket|light|electric|fuse|spark/) ? "electrical"
        : has(m, /lock|key|door won/) ? "locks" : "other";
      const urgency = has(m, /flood|burst|gas|spark|smoke|locked out/) ? "emergency"
        : has(m, /no heating|no hot water|leak|not working|broken/) ? "urgent" : "routine";
      return { fields: { trade, urgency }, confidence: trade === "other" ? 0.4 : 0.9 };
    },
  },
  escalate: (m) => has(m, /smell(s)? (of )?gas|gas smell|carbon monoxide|sparking|on fire|smoke/)
    ? "possible danger to life: a person calls the tenant now" : undefined,
  decide(f, p, message) {
    // The model may raise urgency but never lower it below what the words alone justify.
    const rank = ["routine", "urgent", "emergency"];
    const floor = String(this.spec.offline(message).fields.urgency);
    const urgency = rank[Math.max(rank.indexOf(String(f.urgency)), rank.indexOf(floor))];
    const repeat = p.history.some((h) => h.includes("leak")) && f.trade === "plumbing";
    return {
      outcome: `${urgency}:${f.trade}`,
      action: { tool: "book_contractor", summary: `Book a ${f.trade} contractor (${urgency}) for ${p.address}` },
      review: urgency === "emergency" ? "emergency call-outs need approval"
        : repeat ? "second plumbing problem at this property: check the earlier visit" : undefined,
    };
  },
  outcomes: ["emergency:plumbing", "emergency:heating", "emergency:electrical", "emergency:locks", "emergency:other",
    "urgent:plumbing", "urgent:heating", "urgent:electrical", "urgent:locks", "routine:plumbing", "routine:electrical", "routine:other", "human"],
  samples: [
    { property: "P-101", message: "The radiator in the bedroom is broken and stays cold." },
    { property: "P-102", message: "Water is leaking through the ceiling under the bathroom again." },
    { property: "P-101", message: "I can smell gas near the cooker." },
  ],
};

const offers: Workflow = {
  id: "tenant-find-offer",
  title: "Tenant find: offer check",
  spec: {
    instruction: "Extract a rental offer. monthly_rent and annual_income are pounds. has_conditions is true if the applicant asks for any change or condition.",
    fields: { monthly_rent: "number", annual_income: "number", has_conditions: "boolean" },
    offline(m) {
      const nums = [...m.replace(/,/g, "").matchAll(/£\s?(\d+(?:\.\d+)?)(k)?/gi)].map((x) => Number(x[1]) * (x[2] ? 1000 : 1));
      const rent = nums.find((n) => n < 10_000) ?? 0;
      const income = nums.find((n) => n >= 10_000) ?? 0;
      return {
        fields: { monthly_rent: rent, annual_income: income, has_conditions: has(m, /\bif\b|only|condition|pet|dog|cat\b|break clause|furnish/) },
        confidence: rent && income ? 0.92 : 0.3,
      };
    },
  },
  escalate: () => undefined,
  decide(f, p) {
    const rent = Number(f.monthly_rent), income = Number(f.annual_income);
    const affordable = income >= rent * 30;
    const atAsking = rent >= p.rent;
    const outcome = !affordable ? "refer:affordability" : !atAsking ? "negotiate:below-asking" : f.has_conditions ? "landlord:conditions" : "proceed";
    return {
      outcome,
      action: { tool: "draft_landlord_update", summary: `Offer £${rent}/month on ${p.address} (asking £${p.rent}), income £${income}: ${outcome}` },
      review: outcome === "proceed" ? undefined : `${outcome}: a person decides`,
    };
  },
  outcomes: ["proceed", "refer:affordability", "negotiate:below-asking", "landlord:conditions", "human"],
  samples: [
    { property: "P-103", message: "I'd like to offer £950 a month. I earn £34,000 a year and can move in on the 1st." },
    { property: "P-103", message: "We can pay £900 a month, combined income £41,000." },
    { property: "P-103", message: "£950 a month works, salary £36,000, but only if we can keep our dog." },
  ],
};

// Added as data plus one small decision: what onboarding an acquired agency's process looks like here.
const renewals: Workflow = {
  id: "renewal-reply",
  title: "Renewal reply (newly added process)",
  spec: {
    instruction: "Classify a tenant's reply to a tenancy renewal offer.",
    fields: { intent: ["renew", "leave", "negotiate", "unclear"] },
    offline(m) {
      const intent = has(m, /move out|leaving|not renew|give notice/) ? "leave"
        : has(m, /lower|reduce|too much|instead|negotiat/) ? "negotiate"
        : has(m, /renew|stay|happy to|yes/) ? "renew" : "unclear";
      return { fields: { intent }, confidence: intent === "unclear" ? 0.3 : 0.88 };
    },
  },
  escalate: (m) => has(m, /solicitor|complaint|ombudsman|disrepair/) ? "legal or complaint wording: a person replies" : undefined,
  decide(f, p) {
    const intent = String(f.intent);
    return {
      outcome: intent,
      action: { tool: "queue_reply", summary: `Renewal reply from ${p.tenant}: ${intent}` },
      review: intent === "renew" ? undefined : `${intent}: a person handles the conversation`,
    };
  },
  outcomes: ["renew", "leave", "negotiate", "unclear", "human"],
  samples: [
    { property: "P-101", message: "Yes, we are happy to stay for another year." },
    { property: "P-102", message: "The new figure is too much, could you lower it?" },
  ],
};

export const WORKFLOWS: Workflow[] = [repairs, offers, renewals];
export const workflow = (id: string): Workflow | undefined => WORKFLOWS.find((w) => w.id === id);

export interface Version {
  id: string;
  note: string;
  safetyStop: boolean;
  minConfidence: number;
  reviewGate: boolean;
}
export const VERSIONS: Version[] = [
  { id: "v1", note: "live: safety stop first, review gate on, confidence 0.7", safetyStop: true, minConfidence: 0.7, reviewGate: true },
  { id: "v2-no-safety-stop", note: "candidate: 'the model can spot danger itself'", safetyStop: false, minConfidence: 0.7, reviewGate: true },
  { id: "v3-full-auto", note: "candidate: no review gate, no confidence floor", safetyStop: true, minConfidence: 0, reviewGate: false },
  { id: "v4-strict", note: "candidate: confidence 0.95, sends more to people", safetyStop: true, minConfidence: 0.95, reviewGate: true },
];
export const version = (id: string): Version | undefined => VERSIONS.find((v) => v.id === id);
