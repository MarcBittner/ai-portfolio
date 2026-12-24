export type OptionKey = "same_key" | "once_forward" | "signed_only" | "cancel_first" | "honour_wait";
export type Options = Record<OptionKey, boolean> & { fallback_after: number };
export type Faults = { timeouts: number; repeats: number; disorder: number; lost: number; no_data: number; per_second: number };
export type Targets = { twice: number; nothing: number; late: number };
export type Setup = { options: Options; faults: Faults; targets: Targets };
export type Outcome = "ok" | "twice" | "nothing" | "late" | "unreachable";
export type Event = { at: number; who: "you" | "provider" | "phone" | "stranger"; what: string } & Record<string, string | number>;
export type Case = { outcome: Outcome; cause: string | null; after: number | null; copies: number; events: Event[] };
export type Cause = { outcome: Outcome; cause: string; text: string; fix: OptionKey | "fallback_after" | null; refs: string[] };
export type Check = { id: keyof Targets; count: number; share: number; limit: number; ok: boolean };
export type Rehearsal = {
  orders: number; deadline: number; options: Options; faults: Faults; go: boolean; count: Record<Outcome, number>; checks: Check[];
  causes: Cause[]; calls: number; fallbacks: number; cases: Record<string, Case>;
};
export type Wait = { wait: number; go: boolean; twice: number; nothing: number; late: number; ok: Record<keyof Targets, boolean> };

export const START: Setup = {
  options: { same_key: false, once_forward: false, signed_only: false, cancel_first: false, honour_wait: false, fallback_after: 30 },
  faults: { timeouts: 4, repeats: 9, disorder: 6, lost: 3, no_data: 12, per_second: 34 },
  targets: { twice: 1.5, nothing: 0, late: 1.5 },
};
export const SAFEGUARDS: { id: OptionKey; name: string; does: string }[] = [
  { id: "cancel_first", name: "Cancel the rich message before the SMS", does: "If the provider answers \"delivered\", no SMS goes out." },
  { id: "once_forward", name: "Take each callback once, never backwards", does: "Repeats and older statuses are answered 200 and ignored." },
  { id: "same_key", name: "Use one key for every try", does: "The provider sees a retry and returns the first message." },
  { id: "honour_wait", name: "Wait as long as the provider says", does: "A 429 answer sets the time of the next try." },
  { id: "signed_only", name: "Check the callback signature", does: "A callback without the shared secret is answered 401." },
];
export const FAULTS: { id: keyof Faults; name: string; unit: string; max: number; min: number }[] = [
  { id: "timeouts", name: "Requests taken, but answered too late", unit: "%", min: 0, max: 60 },
  { id: "repeats", name: "Callbacks that come twice", unit: "%", min: 0, max: 60 },
  { id: "disorder", name: "\"Sent\" callbacks that come after \"delivered\"", unit: "%", min: 0, max: 60 },
  { id: "lost", name: "Delivery receipts that never come", unit: "%", min: 0, max: 60 },
  { id: "no_data", name: "Phones that cannot get rich messages for a while", unit: "%", min: 0, max: 60 },
  { id: "per_second", name: "Requests the provider takes in a second", unit: "", min: 5, max: 1000 },
];
export const OUTCOME: Record<Outcome, string> = { ok: "got it once, in time", twice: "got it twice", nothing: "got nothing", late: "got it late", unreachable: "cannot be reached" };

export async function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try { r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal }); }
  catch (e) { if (signal?.aborted) throw e; throw new Error("The server did not answer. Try again in a moment."); }
  const d = await r.json().catch(() => ({ detail: "The server gave an answer that cannot be read. Try again in a moment." }));
  if (!r.ok) throw new Error(String(d.detail));
  return d as T;
}

/** One trace line in words. */
export function say(e: Event): string {
  const m = e.message ? ` ${String(e.message).replace("-", "\u2011")}` : "";
  switch (e.what) {
    case "send": return `Sends the ${e.channel === "rich" ? "rich message" : "SMS"}${Number(e.attempt) > 1 ? `, try ${e.attempt}` : ""}, key ${String(e.key).replace("-", "\u2011")}`;
    case "accepted": return `Takes it as message${m}`;
    case "same key": return `Knows this key and returns message${m}`;
    case "timeout": return "No answer after 10 s. The app does not know if it was taken";
    case "refused": return `Too many requests (429), wait ${e.retry_after} s`;
    case "gave up": return "Gives up after four tries";
    case "callback": return `Callback: ${e.status},${m}`;
    case "same callback again": return `The same callback again: ${e.status},${m}`;
    case "callback sent again": return `Sends the refused callback again: ${e.status},${m}`;
    case "error answer": return e.code === 404 ? `Answers 404: does not know message${m} yet` : `Answers ${e.code}`;
    case "status": return `Status is now ${e.status}${e.was && e.was !== "new" ? `, was ${e.was}` : ""}`;
    case "ignored callback": return `Ignores it: ${e.status} is old news`;
    case "refused callback": return "Refuses it: the signature is wrong";
    case "forged callback": return `Forged callback: ${e.status},${m}`;
    case "fallback": return `Falls back to SMS: ${e.why}. Status was ${e.status}`;
    case "cancel": return `Asks to cancel${m}`;
    case "cancel answer": return e.state === "cancelled" ? `Cancelled${m}` : `Too late to cancel:${m} is ${e.state}`;
    case "no fallback": return "Sends no SMS: the provider says it was delivered";
    case "arrived": return `Shows the ${e.channel === "rich" ? "rich message" : "SMS"}${m}${e.held ? `. Until now it ${e.held === "off" ? "was off" : "had no data"}` : ""}`;
    default: return e.what;
  }
}

/** The page the customer's team keeps. Every number comes from the rehearsal it was made from. */
export function handoff(r: Rehearsal): string {
  const on = SAFEGUARDS.filter((s) => r.options[s.id]), off = SAFEGUARDS.filter((s) => !r.options[s.id]);
  const label = { twice: "Got it twice", nothing: "Got nothing, but could have", late: `Got it after more than ${r.deadline} s` };
  const lost = r.causes.filter((c) => c.outcome === "unreachable").flatMap((c) => c.refs);
  const usual = (r.fallbacks * 100) / r.orders;
  return [
    r.go ? "SIGNED OFF IN REHEARSAL" : "NOT READY TO GO LIVE",
    "",
    `Rehearsed with ${r.orders} invented customers and simulated faults. Other customers would give somewhat other counts.`,
    ...r.checks.map((c) => `${c.ok ? "PASS" : "FAIL"}  ${label[c.id]}: ${c.count} (${c.share}%), limit ${c.limit}%`),
    `      Cannot be reached on either channel: ${r.count.unreachable}${lost.length ? `. Ask the shop to check ${lost.join(", ")}` : ""}.`,
    "",
    "SETTINGS",
    `Fallback to SMS after ${r.options.fallback_after} s without a delivery receipt`,
    ...on.map((s) => `ON    ${s.name}. ${s.does}`),
    ...off.map((s) => `OFF   ${s.name}`),
    "",
    "WHAT TO WATCH AFTER GO-LIVE",
    `Share of customers who get the SMS: ${usual.toFixed(1)}% in this rehearsal. Measure it live in the first days, and look into a sudden rise.`,
    "Orders with two message ids that were both delivered. Each one is a customer who got it twice.",
    "Callbacks answered 401 or 404. A few 404 are normal after timeouts. A 401 is a wrong secret or a stranger.",
    ...(r.causes.length ? ["", "WHAT IS LEFT", ...r.causes.map((c) => `${c.refs.length} ${OUTCOME[c.outcome]}: ${c.text} Example: ${c.refs[0]}`)] : []),
    "",
    "THE FAULTS IN THIS REHEARSAL",
    ...FAULTS.map((f) => `${f.name}: ${r.faults[f.id]}${f.unit}`),
  ].join("\n");
}
