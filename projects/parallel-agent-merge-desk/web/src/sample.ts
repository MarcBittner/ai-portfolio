import type { Files, Reply, Workspace } from "./types.ts";

const raw = import.meta.glob("../sample/**/*.ts", { query: "?raw", import: "default", eager: true }) as Record<string, string>;

function folder(path: string): Files {
  const start = `../sample/${path}/`;
  return Object.fromEntries(Object.entries(raw).filter(([p]) => p.startsWith(start)).map(([p, text]) => [p.slice(start.length), text]));
}

const TICKETS: [id: string, name: string, ticket: string][] = [
  ["price-test", "Price test at checkout", "Half of the visitors see $149 instead of $179."],
  ["same-group", "Same test group on each device", "After sign-in a patient stays in one test group on phone and laptop."],
  ["pause", "Pause a plan", "A patient can pause and come back. Coming back gives $30 off."],
  ["refill-early", "Ship refills three days early", "Medication leaves three days before it is due, also when a payment is late."],
  ["funnel", "Intake events for the funnel", "Analytics sees which state and which ad an intake came from."],
  ["thyroid", "Ask about thyroid history", "A thyroid history sends the patient to a clinician before checkout."],
  ["coupon", "Coupon START40", "$40 off the first order."],
  ["retry", "Retry a renewal after a timeout", "When the bank does not answer, the renewal is tried once more."],
];

export function sample(): Workspace {
  return {
    base: folder("base"),
    rules: raw["../sample/rules.ts"],
    read: {
      "price.ts": "money", "discounts.ts": "money", "checkout.ts": "money", "billing.ts": "money",
      "refill.ts": "patient safety", "intake.ts": "patient safety", "subscription.ts": "patient safety", "events.ts": "patient data",
    },
    branches: TICKETS.map(([id, name, ticket]) => {
      const { "checks.ts": checks, ...files } = folder(`branches/${id}`);
      return { id, name, ticket, files, checks, version: 1 };
    }),
  };
}

/** Prepared answers for the sample, so that sending a branch back also works when no model is connected. */
export function replies(id: string): Reply[] {
  return [1, 2].map((n) => folder(`replies/${id}/${n}`)).filter((f) => Object.keys(f).length)
    .map(({ "checks.ts": checks, ...files }) => (checks ? { files, checks } : { files }));
}
