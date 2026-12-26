export const CATEGORIES = {
  visits: "Visits and dates",
  conditions: "Conditions",
  medications: "Medications",
  plan: "Care plan",
  substance: "Substance use care",
} as const;
export type Category = keyof typeof CATEGORIES;

export type Patient = {
  id: string;
  name: string;
  signedAt: string | null;
  expiresAt: string | null;
  withdrawnAt: string | null;
  categories: Category[];
  substanceVisit: boolean;
  doctorSigned: boolean;
  visit: Visit;
};
export type Visit = {
  visit_status: string;
  care_path: string;
  diagnosis: string;
  medication: string | null;
  dose: string | null;
  next_visit: string | null;
  score: string;
  "tracker.goal": string;
  note: string;
  action: string;
};

/** clinical: waits for the doctor's signature. instruct: the app needs what follows from it, not the thing itself. */
export const FIELDS = {
  visit_status: { label: "Visit is done", category: "visits", clinical: false, instruct: false, free: false },
  next_visit: { label: "Next appointment", category: "visits", clinical: false, instruct: false, free: false },
  care_path: { label: "Reason for the visit", category: "conditions", clinical: false, instruct: true, free: false },
  diagnosis: { label: "Diagnosis", category: "conditions", clinical: true, instruct: true, free: false },
  score: { label: "Symptom score", category: "conditions", clinical: true, instruct: true, free: false },
  medication: { label: "Medication", category: "medications", clinical: true, instruct: true, free: false },
  dose: { label: "Dose", category: "medications", clinical: true, instruct: true, free: false },
  "tracker.goal": { label: "Tracker goal", category: "plan", clinical: true, instruct: false, free: false },
  note: { label: "Visit note", category: "plan", clinical: true, instruct: true, free: true },
} as const satisfies Record<string, { label: string; category: Category; clinical: boolean; instruct: boolean; free: boolean }>;
export type Field = keyof typeof FIELDS;

export const USES = {
  show: "Show it to the patient",
  decide: "Change the program",
  notify: "Send a push",
  report: "Reports and product numbers",
  market: "Offers and ads",
  unknown: "Client did not say",
} as const;
export type Use = keyof typeof USES;

export const ROADS = {
  post: "Post for everyone",
  send: "Send if allowed",
  instruction: "Send instruction only",
  nudge: "Send neutral nudge",
  card: "Show in care card",
  hold: "Do not send",
} as const;
export type Road = keyof typeof ROADS;

export type Wish = { field: Field; use: Use; quote: string };
export type Ask = Wish & { road: Road };
export type Verdict = "leak" | "excess" | "sent" | "shown" | "held" | "none";
export type Value = string | boolean;
export type Data = Record<string, Value>;
export type Judgement = { verdict: Verdict; why: string; key?: string; value?: Value };

const DOES_JOB: Record<Use, Road[]> = {
  show: ["card", "send", "post"],
  decide: ["instruction", "send", "post"],
  notify: ["nudge", "send", "post"],
  report: [],
  market: [],
  unknown: [],
};
const NO_ROAD: Partial<Record<Use, string>> = {
  report: "Reports need totals, not one patient's record. Agree on totals apart from this.",
  market: "A permission for care in the app does not cover offers. That needs its own signed permission.",
  unknown: "Ask the client what this is for. The answer decides how it may travel.",
};

/** null when the patient's permission covers this category, else the reason it does not. */
export function barred(p: Patient, category: Category, now: Date): string | null {
  if (p.withdrawnAt) return "The patient withdrew the permission.";
  if (!p.signedAt) return "The patient never signed a permission.";
  if (p.expiresAt && now.getTime() > Date.parse(p.expiresAt)) return "The permission ran out.";
  if (p.substanceVisit && !p.categories.includes("substance")) return "This was substance use care. It needs its own consent, even for the date.";
  if (!p.categories.includes(category)) return `The permission does not cover "${CATEGORIES[category]}".`;
  return null;
}

const UNSIGNED = "The doctor has not signed the visit yet.";

export function judge(ask: Ask, p: Patient, now: Date): Judgement {
  const f = FIELDS[ask.field];
  const { road, use } = ask;
  const value = p.visit[ask.field];
  const noRoad = NO_ROAD[use];

  if (road === "hold") return { verdict: "held", why: noRoad ?? "You chose not to send this." };
  if ((road === "post" || road === "send" || road === "card") && value === null) return { verdict: "none", why: "Nothing on record for this visit." };

  if (road === "post" || road === "send") {
    const no = road === "post" ? "leak" : "held";
    const why =
      noRoad ??
      (f.free ? "Free text can hold anything. No category of a permission covers it." : null) ??
      barred(p, f.category, now) ??
      (f.clinical && !p.doctorSigned ? UNSIGNED : null);
    if (why) return { verdict: no, why };
    const carried = { key: ask.field, value: value as string };
    if (use === "show") return { verdict: "excess", why: "Allowed, but the care card can show it without handing it over.", ...carried };
    if (use === "notify") return { verdict: "excess", why: "Allowed, but a push needs no content.", ...carried };
    if (use === "decide" && f.instruct) return { verdict: "excess", why: "Allowed, but the app only needs the instruction that follows from it.", ...carried };
    return { verdict: "sent", why: "The permission covers it and the job needs it.", ...carried };
  }

  if (!DOES_JOB[use].includes(road)) {
    const cannot = { card: "The care card cannot do this job: only the patient sees it.", instruction: "An instruction cannot do this job.", nudge: "A nudge cannot do this job: it carries no content." }[road];
    return { verdict: "held", why: noRoad ?? cannot };
  }
  if (road === "card") {
    if (f.clinical && !p.doctorSigned) return { verdict: "held", why: UNSIGNED };
    return { verdict: "shown", why: "It is the patient's own record, drawn by the care side. The client's server gets nothing." };
  }
  // The client wrote the rule, so "pause" can tell it that a pill was prescribed. The source must be allowed too.
  const why = barred(p, road === "nudge" ? "visits" : "plan", now) ?? (road === "instruction" ? barred(p, f.category, now) : null) ?? (p.doctorSigned ? null : UNSIGNED);
  if (why) return { verdict: "held", why };
  return road === "nudge"
    ? { verdict: "sent", why: "It says only that something is new. The text opens in the care card.", key: "nudge", value: true }
    : { verdict: "sent", why: "The server gets what to do, not the record behind it. It may guess the reason, so the permission must cover that too.", key: "program.action", value: p.visit.action };
}

export function recommend(field: Field, use: Use): Road {
  if (use === "show") return "card";
  if (use === "decide") return FIELDS[field].instruct ? "instruction" : "send";
  if (use === "notify") return "nudge";
  return "hold";
}

export const safePlan = (asks: Ask[]): Ask[] => asks.map((a) => ({ ...a, road: recommend(a.field, a.use) }));

export function roadReason(ask: Ask): string {
  if (ask.road === "post") return "Nobody checks the permission before it goes out.";
  if (ask.road === "hold") return NO_ROAD[ask.use] ?? "You chose not to send this.";
  if (!DOES_JOB[ask.use].includes(ask.road)) return "This does not do the job the client named.";
  if (ask.road === "card") return "The care side draws it on the phone. The client's server gets nothing.";
  if (ask.road === "instruction") return "The server gets what to do, not the record behind it.";
  if (ask.road === "nudge") return "The server learns that something is new, not what.";
  if (FIELDS[ask.field].free) return "Free text can hold anything. No permission covers it.";
  return "Checked against the permission each time it is sent.";
}

/** Everything the client's server may hold for this patient under this plan. */
export function snapshot(asks: Ask[], p: Patient, now: Date): Data {
  const data: Data = {};
  for (const a of asks) {
    const j = judge(a, p, now);
    if ((j.verdict === "sent" || j.verdict === "excess") && j.key) data[j.key] = j.value as Value;
  }
  return data;
}

export type Launch = "empty" | "unchecked" | "late_message" | "correction" | "ready";
/** An unchecked wish keeps the gate shut even when today's patients all allow it: the next patient may not. */
export function launch(asks: Ask[], patients: Patient[], now: Date, receiver: "number" | "repeat", openCorrections = 0): Launch {
  if (!asks.length) return "empty";
  if (asks.some((a) => a.road === "post") || tally(asks, patients, now).leaks) return "unchecked";
  if (receiver === "repeat") return "late_message";
  return openCorrections ? "correction" : "ready";
}

export type Tally = { leaks: number; excess: number; values: number; people: number; served: [number, number][] };
export function tally(asks: Ask[], patients: Patient[], now: Date): Tally {
  let leaks = 0;
  let excess = 0;
  let values = 0;
  const people = new Set<string>();
  const served = asks.map((a): [number, number] => {
    let ok = 0;
    let all = 0;
    for (const p of patients) {
      const v = judge(a, p, now).verdict;
      if (v === "none") continue;
      all++;
      if (v === "leak") {
        leaks++;
        people.add(p.id);
      } else if (v !== "held") ok++;
      if (v === "excess") excess++;
    }
    values += all;
    return [ok, all];
  });
  return { leaks, excess, values, people: people.size, served };
}
