import type { Decision, Incident, Replay, Settings } from "./types";

export const START = 20;
export const END = 40;
export const defaults: Settings = { caps: [50, 40, 25], retest: 0, incident: "none", now: 20, buyer: 0 };
export const SHARES = [0, 0.01, 0.02, 0.05, 0.1, 0.2];
export const MAX_CAP = 240;
export const DRAWS = 3; // hours of traffic the retest advice averages over

export const incidentText: Record<Incident, { start: string; stop: string; name: string }> = {
  none: { start: "", stop: "", name: "Quiet hour" },
  sdk: { start: "Push SDK config 84", stop: "Roll back config 84", name: "SDK config 84" },
  pause: { start: "Buyer pauses iOS campaigns", stop: "Buyer resumes campaigns", name: "Buyer pause" },
};

export const usd = (v: number, digits = 2) => (v < 0 ? "-" : "") + "$" + Math.abs(v).toFixed(digits);
export const pct = (v: number, digits = 0) => (v * 100).toFixed(digits) + "%";

export function validCap(v: number): boolean {
  return Number.isInteger(v) && v >= 1 && v <= MAX_CAP;
}

export function toHash(s: Settings): string {
  return `#caps=${s.caps.join(",")}&retest=${s.retest}&incident=${s.incident}&now=${s.now}&buyer=${s.buyer}`;
}

export function fromHash(hash: string): Settings {
  const q = new URLSearchParams(hash.replace(/^#/, ""));
  const caps = (q.get("caps") ?? "").split(",").map(Number);
  const incident = q.get("incident") as Incident;
  const now = Number(q.get("now"));
  const retest = Number(q.get("retest"));
  const buyer = Number(q.get("buyer"));
  const s: Settings = {
    caps: caps.length === 3 && caps.every(validCap) ? (caps as Settings["caps"]) : defaults.caps,
    retest: SHARES.includes(retest) ? retest : defaults.retest,
    incident: incident in incidentText ? incident : defaults.incident,
    now: now === 40 || now === 60 ? now : 20,
    buyer: buyer === 1 || buyer === 2 ? buyer : 0,
  };
  if (s.incident === "none") s.now = 20;
  if (s.now === 20) s.incident = "none";
  return s;
}

export function meanOf(v: number[], from: number, to: number): number {
  const part = v.slice(from, to);
  return part.reduce((a, b) => a + b, 0) / Math.max(1, part.length);
}

/** Change of the last five minutes against minutes 5 to 20, for one policy. */
export function change(r: Replay, policy: number): number {
  const v = r.policies[policy].revenue;
  return meanOf(v, r.minutes - 5, r.minutes) / Math.max(1e-9, meanOf(v, 5, START)) - 1;
}

const BACK = -0.03; // within 3% of the quiet part counts as normal

function compared(c: number): string {
  if (c > BACK) return "is back to normal";
  return `still earns ${pct(-c)} less than before`;
}

export function headline(r: Replay, s: Settings): string {
  const [even, learner, aware] = [0, 1, 2].map((i) => meanOf(r.policies[i].revenue, r.minutes - 5, r.minutes));
  const b = r.buyers[s.buyer] ?? r.buyers[0];
  if (s.now === 20) {
    const room = b.cap >= b.offered ? `can take all ${b.offered.toFixed(0)} requests a second we have for it` : `takes ${b.cap} of the ${b.offered.toFixed(0)} requests a second it could get`;
    return `${b.name} ${room}. Over the last five minutes, choosing by expected revenue earned ${usd(aware)} a minute from all three buyers. Choosing at random earned ${usd(even)}.`;
  }
  if (s.now === 40) {
    const lost = change(r, 2);
    const cause = s.incident === "sdk" ? "The new config went out 20 minutes ago." : "The buyer stopped its iOS campaigns 20 minutes ago.";
    if (lost > -0.01) return `${cause} The exchange earns about as much as before.`;
    const moved = r.buyers[0].cut > 0; // both incidents hit the first buyer
    return `${cause} The exchange now earns ${pct(-lost)} less, ${moved ? "and both learners have moved the cap to other inventory" : "and no other inventory can fill in, because all of it is sent already"}.`;
  }
  const undone = s.incident === "sdk" ? "The config was rolled back 20 minutes ago." : "The buyer came back 20 minutes ago.";
  const gap = aware - learner;
  const bothBack = change(r, 1) > BACK && change(r, 2) > BACK;
  const tail = bothBack || Math.abs(gap) * 60 < 5 ? "" : ` That is a gap of ${usd(gap * 60, 0)} an hour.`;
  return `${undone} The bid-rate learner ${compared(change(r, 1))}. The signal-aware shaper ${compared(change(r, 2))}.${tail}`;
}

export function worstLoss(revenue: number[][], row: number): number {
  return Math.max(...revenue[row].map((v, c) => Math.max(...revenue.map((r) => r[c])) - v));
}

export function decisionText(d: Decision): string {
  if (d.refused) return d.refused;
  if (!d.known) return "The replay has no traffic from this country, so there is no estimate.";
  const why = d.missing ? " It lacks the SKAdNetwork data this buyer needs." : "";
  if (d.cut === 0) return "Sent. The cap is not reached, so every request fits.";
  const worth = (d.guess ? `Too few requests like this were sent to know their worth. ${usd(d.value)} per 1,000 is a guess from the buyer's average.` : `Requests like this earn ${usd(d.value)} per 1,000.`) + ` The cap ends at ${usd(d.cut)}.`;
  if (d.chance >= 0.995) return `Sent. ${worth}${why}`;
  if (d.chance < 0.005) return `Dropped. ${worth}${why}`;
  return `Sent with a chance of ${pct(d.chance)}. ${worth}${why}`;
}
