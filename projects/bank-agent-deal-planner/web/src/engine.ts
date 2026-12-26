export type Market = "US" | "UK" | "EU" | "Other";
export type Channel = "sms" | "rcs" | "whatsapp" | "voice" | "email" | "app" | "web";
export type Job = "notify" | "marketing" | "talk" | "account_data" | "card" | "pay_page" | "login" | "approve_payment" | "change_terms";
export interface Step {
  id: string; label: string; channel: Channel; direction: "out" | "in"; by: "ai" | "person" | "system"; job: Job;
  consent: boolean; disclosed: boolean; person: boolean; fallback: boolean;
  /** Consent will be collected before launch. */
  collect?: boolean;
}
export interface Deal {
  id: string; name: string; region: string; market: Market; value: number; now: number; helped: number; hours: number;
  decision: number; start: number; sponsor: boolean; risk: boolean; dated: boolean; flow: Step[];
}
export interface Assumptions { consent: number; register: number; template: number; app: number }
export const MAX_CAPACITY = 80;
export const ASSUMPTIONS: Assumptions = { consent: 6, register: 3, template: 1, app: 4 };

export interface Fix { id: string; label: string; note: string }
export interface Finding { rule: string; step: string; kind: "stop" | "time"; title: string; why: string; source: string; weeks: number; fixes: Fix[] }

export const FACTS = [
  ["sponsor", "a named sponsor with budget"], ["risk", "a meeting held with the bank's risk team"], ["dated", "the decision date in writing"],
] as const;
export const CHANNELS: Record<Channel, string> = { sms: "SMS", rcs: "RCS", whatsapp: "WhatsApp", voice: "Voice", email: "Email", app: "Bank app", web: "Payment page" };
export const JOBS: Record<Job, string> = {
  notify: "Tell the customer something", marketing: "Offer a product", talk: "Hold a conversation", account_data: "Show account data",
  card: "Take a card number", pay_page: "Send to a payment page", login: "Check who it is", approve_payment: "Approve a payment", change_terms: "Change payment terms",
};
const CHAT: Channel[] = ["sms", "rcs", "whatsapp", "email"];

export const FIXES: Record<string, Fix> = {
  call_in: { id: "call_in", label: "Text first, the customer calls in", note: "The AI answers the call and does not place it. The text assumes the customer gave this number to the bank for this account." },
  collect: { id: "collect", label: "Collect consent before launch", note: "Adds the weeks you set for collecting consent." },
  pay_page: { id: "pay_page", label: "Send a link to a payment page", note: "The card number stays out of the conversation and out of its logs." },
  app: { id: "app", label: "Approve in the bank app", note: "Adds the weeks you set for app approval." },
  disclose: { id: "disclose", label: "Say it is an AI in the first line", note: "One sentence at the start." },
  person: { id: "person", label: "A person confirms the change", note: "The AI prepares it, a person can refuse it." },
  fallback: { id: "fallback", label: "Fall back to SMS", note: "Phones without RCS get the same message as text." },
};
const FIX_CHANGES: Record<string, Partial<Step>> = {
  collect: { consent: true, collect: true }, app: { channel: "app" }, disclose: { disclosed: true }, person: { person: true }, fallback: { fallback: true },
  pay_page: { job: "pay_page" },
};

export function checkFlow(d: Deal, a: Assumptions): Finding[] {
  const out: Finding[] = [];
  const europe = d.market === "UK" || d.market === "EU";
  const once = (rule: string) => out.some((f) => f.rule === rule);
  for (const s of d.flow) {
    const add = (rule: string, kind: Finding["kind"], title: string, why: string, source: string, fixes: string[], weeks = 0) =>
      out.push({ rule, kind, title, why, source, weeks, step: s.id, fixes: fixes.map((x) => FIXES[x]) });
    const chat = CHAT.includes(s.channel);
    if (d.market === "US" && s.channel === "voice" && s.direction === "out" && s.by === "ai" && !s.consent)
      add("ai_call", "stop", "AI voice calls out without recorded consent", "US rules treat an AI voice as an artificial voice. The customer must agree before the call.",
        "TCPA, FCC ruling 24-17", s.job === "marketing" ? ["collect"] : ["call_in", "collect"]);
    else if (s.job === "marketing" && s.direction === "out" && !s.consent && (["sms", "rcs", "whatsapp"].includes(s.channel) || (s.channel === "voice" && s.by === "ai") || (europe && s.channel === "email")))
      add("marketing", "stop", "Offer made without consent", "A product offer by message or by an AI voice needs the customer's consent first.",
        d.market === "US" ? "TCPA" : d.market === "UK" ? `PECR, regulation ${s.channel === "voice" ? 19 : 22}` : d.market === "EU" ? "ePrivacy Directive, article 13" : "House rule, check local law", ["collect"]);
    if (s.job === "card" && (chat || (s.channel === "voice" && s.by === "ai")))
      add("card", "stop", "Card number inside the conversation", "The number would sit in message logs, recordings and the AI's transcript, and pull all of them into the card audit.",
        "PCI DSS 4.0.1, requirements 3 and 4.2.2", ["pay_page"]);
    if (europe && s.job === "approve_payment" && ["sms", "rcs", "whatsapp", "email"].includes(s.channel))
      add("sca", "stop", "Payment approved by a code alone", "A code by message proves one thing only, that the customer has the phone. Payment approval needs two independent proofs.",
        "Strong authentication standard (SCA-RTS), articles 4 and 5", ["app"]);
    if (d.market === "EU" && s.by === "ai" && !s.disclosed)
      add("disclose", "stop", "The AI does not say it is an AI", "People must be told that they are talking to an AI.", "EU AI Act, article 50(1)", ["disclose"]);
    if (s.by === "ai" && s.job === "change_terms" && !s.person)
      add("alone", "stop", "The AI changes payment terms alone", "No person can step in when the customer is in difficulty or the AI is wrong.",
        d.market === "EU" ? "GDPR, article 22" : d.market === "UK" ? "UK GDPR, automated decisions" : "House rule", ["person"]);
    if (s.channel === "rcs" && !s.fallback)
      add("reach", "stop", "RCS with no second channel", "Phones without RCS receive nothing, and nobody finds out.", "House rule", ["fallback"]);
    if (s.collect && !once("collect")) add("collect", "time", "Consent to collect", "Customers have to agree before the first contact.", "Your lead time", [], a.consent);
    if (d.market === "US" && s.channel === "sms" && !once("register"))
      add("register", "time", "Brand and campaign registration", "US carriers block business texts from numbers that are not registered.", "Your lead time", [], a.register);
    if (s.channel === "whatsapp" && s.direction === "out" && !once("template"))
      add("template", "time", "Message template approval", "The first message to a customer must use an approved template.", "Your lead time", [], a.template);
    if (s.channel === "app" && s.job === "approve_payment" && !once("app"))
      add("app", "time", "Approval screen in the bank app", "The bank has to build and test it.", "Your lead time", [], a.app);
  }
  return out;
}

export function applyFix(d: Deal, fix: string, stepId: string): Deal {
  const flow = d.flow.flatMap((s): Step[] => {
    if (s.id !== stepId) return [s];
    const label = { pay_page: "Link to the payment page", app: "Customer approves in the bank app", person: `${s.label}, a person confirms` }[fix] ?? s.label;
    if (fix !== "call_in") return [{ ...s, ...FIX_CHANGES[fix], label }];
    return [
      { ...s, id: `${s.id}-text`, label: "Text with the number to call", channel: "sms", by: "system", job: "notify", consent: true },
      { ...s, direction: "in", label: "AI answers when the customer calls" },
    ];
  });
  return { ...d, flow };
}

/** Applies the first fix of every stop. */
export function redraw(d: Deal, a: Assumptions): { deal: Deal; steps: string[] } {
  const steps: string[] = [];
  let deal = d;
  for (let i = 0; i < 60; i++) {
    const f = checkFlow(deal, a).find((x) => x.kind === "stop");
    if (!f) break;
    deal = applyFix(deal, f.fixes[0].id, f.step);
    steps.push(f.fixes[0].label);
  }
  return { deal, steps: [...new Set(steps)] };
}

export type State = "open" | "redraw" | "date" | "late" | "nolift";
export interface Standing { state: State; worth: number; facts: number; last: number; lead: number; stops: Finding[] }

export function standing(d: Deal, a: Assumptions): Standing {
  const found = checkFlow(d, a);
  const stops = found.filter((f) => f.kind === "stop");
  const lead = Math.max(0, ...found.map((f) => f.weeks));
  const facts = FACTS.filter(([k]) => d[k]).length;
  const last = d.decision - 1;
  const lift = (d.value * Math.max(0, d.helped - d.now) * facts) / 300;
  const state: State = last < 1 ? "late" : stops.length ? "redraw" : lead > d.start ? "date" : lift <= 0 ? "nolift" : "open";
  return { state, worth: state === "open" ? lift : 0, facts, last, lead, stops };
}

export interface Work { id: string; hours: number; last: number; worth: number }
export type Weeks = Record<string, Record<number, number>>;

/** The set of jobs worth most that all finish by their last useful week. Exact, in half-hour steps. */
export function solve(jobs: Work[], capacity: number): { chosen: string[]; worth: number; weeks: Weeks } {
  const js = jobs.filter((j) => j.worth > 0 && j.last >= 1).map((j) => ({ ...j, h: Math.round(j.hours * 2) }))
    .sort((x, y) => x.last - y.last || (x.id < y.id ? -1 : 1));
  const cap = Math.round(capacity * 2);
  const top = Math.min(js.reduce((s, j) => s + j.h, 0), cap * Math.max(0, ...js.map((j) => j.last)));
  let best = new Float64Array(top + 1).fill(-1);
  best[0] = 0;
  const took: Uint8Array[] = [];
  for (const j of js) {
    const next = best.slice();
    const t = new Uint8Array(top + 1);
    for (let used = j.h; used <= Math.min(top, cap * j.last); used++) {
      const before = best[used - j.h];
      if (before >= 0 && before + j.worth > next[used] + 1e-9) { next[used] = before + j.worth; t[used] = 1; }
    }
    took.push(t);
    best = next;
  }
  let at = 0;
  for (let i = 1; i <= top; i++) if (best[i] > best[at] + 1e-9) at = i;
  const worth = best[at];
  const kept: typeof js = [];
  for (let i = js.length - 1; i >= 0; i--) if (took[i][at]) { kept.unshift(js[i]); at -= js[i].h; }
  return { chosen: kept.map((j) => j.id), worth, weeks: lay(kept, cap) };
}

function lay(kept: { id: string; h: number }[], cap: number): Weeks {
  const weeks: Weeks = {};
  let used = 0;
  for (const j of kept) {
    weeks[j.id] = {};
    for (let left = j.h; left > 0 && cap > 0;) {
      const w = Math.floor(used / cap) + 1;
      const now = Math.min(left, cap * w - used);
      weeks[j.id][w] = now / 2;
      used += now; left -= now;
    }
  }
  return weeks;
}

const jobOf = (d: Deal, a: Assumptions): Work => { const s = standing(d, a); return { id: d.id, hours: d.hours, last: s.last, worth: s.worth }; };

export function plan(deals: Deal[], capacity: number, a: Assumptions) {
  return solve(deals.map((d) => jobOf(d, a)), capacity);
}

/** What happens when the largest contract is served first and nobody checks the design. */
export function biggestFirst(deals: Deal[], capacity: number, a: Assumptions) {
  const kept: { d: Deal; last: number }[] = [];
  const fits = (set: typeof kept) => set.every((x) => set.filter((y) => y.last <= x.last).reduce((s, y) => s + y.d.hours, 0) <= capacity * x.last);
  for (const d of [...deals].sort((x, y) => y.value - x.value)) {
    const mine = { d, last: d.decision - 1 };
    if (mine.last >= 1 && fits([...kept, mine])) kept.push(mine);
  }
  return {
    chosen: kept.map((x) => x.d.id),
    worth: kept.reduce((s, x) => s + standing(x.d, a).worth, 0),
    wasted: kept.filter((x) => standing(x.d, a).worth === 0).reduce((s, x) => s + x.d.hours, 0),
  };
}

export interface Way { kind: "redraw" | "date" | "fact" | "hours" | "capacity"; text: string; enters: boolean; out: string[]; hours?: number; worth: number }

/** Single changes that would bring a deal into the plan, each tested by planning again. */
export function wayIn(deals: Deal[], id: string, capacity: number, a: Assumptions): Way[] {
  const d = deals.find((x) => x.id === id)!;
  const base = plan(deals, capacity, a).chosen;
  if (base.includes(id)) return [];
  const test = (changed: Deal, cap = capacity) => {
    const p = plan(deals.map((x) => (x.id === id ? changed : x)), cap, a);
    return { enters: p.chosen.includes(id), out: base.filter((x) => !p.chosen.includes(x)), worth: standing(changed, a).worth };
  };
  const s = standing(d, a);
  if (s.state === "late") return [];
  if (s.state === "redraw") {
    const r = redraw(d, a);
    const later = { ...r.deal, start: Math.max(d.start, standing(r.deal, a).lead) };
    const moved = later.start > d.start ? `, and agree a start in week ${later.start}` : "";
    return [{ kind: "redraw", text: `Change the design: ${r.steps.map((x) => x[0].toLowerCase() + x.slice(1)).join("; ")}${moved}`, ...test(later) }];
  }
  if (s.state === "date") return [{ kind: "date", text: `Agree a start in week ${s.lead} instead of week ${d.start}`, ...test({ ...d, start: s.lead }) }];
  const ways: Way[] = [];
  for (const [k, name] of FACTS) {
    if (d[k]) continue;
    const t = test({ ...d, [k]: true });
    if (t.enters) ways.push({ kind: "fact", text: `Get ${name}`, ...t });
  }
  if (s.worth > 0) {
    // A smaller ask of equal worth never fits worse, so halving the range finds the largest one that gets in.
    let low = 0, high = Math.round(d.hours * 2);
    while (high - low > 1) {
      const mid = (low + high) >> 1;
      if (test({ ...d, hours: mid / 2 }).enters) low = mid; else high = mid;
    }
    if (low) ways.push({ kind: "hours", hours: low / 2, text: `Ask for ${low / 2} ${low === 2 ? "hour" : "hours"} instead of ${d.hours}`, ...test({ ...d, hours: low / 2 }) });
    for (let more = 1; more <= 20 && capacity + more <= MAX_CAPACITY; more++) {
      const t = test(d, capacity + more);
      if (t.enters) { ways.push({ kind: "capacity", hours: more, text: `Find ${more} more specialist ${more === 1 ? "hour" : "hours"} a week`, ...t }); break; }
    }
  }
  return ways;
}
