/** How long an emergency alert takes to reach people. A flow model in steps of one second. */
export interface Platform {
  lookup: number; // recipients found per second
  sms: number; push: number; voice: number; // messages per second
  smsShare: number; pushShare: number; voiceShare: number; // share of people who can be reached on the channel
  lane: number; // 1: alerts do not wait behind routine mail
  second: number; // 1: a second text provider is connected
  watch: number; // 1: a failing provider is noticed and switched by the system
  secondRate: number;
  spare: number; // 1: losing a zone costs no capacity
  manualSwitch: number; watchSwitch: number; // seconds until the second provider takes over
  zoneShare: number; // capacity left after losing a zone
}
export type Effect = Partial<Pick<Platform, "lookup" | "sms" | "push" | "voice" | "secondRate" | "lane" | "second" | "watch" | "spare">>;
export interface Load { people: number; routine: number; smsDown: boolean; zoneLost: boolean }
export type Step = "routine" | "lookup" | "sms" | "voice" | "outage" | "zone";

export const HORIZON = 3600;

export function effective(p: Platform, effects: Effect[]): Platform {
  const out = { ...p };
  for (const e of effects) for (const [k, v] of Object.entries(e) as [keyof Effect, number][]) out[k] = Math.max(out[k], v);
  return out;
}

/** Share of people reached after each second, on the first channel that arrives. */
export function run(p: Platform, load: Load, until = HORIZON): number[] {
  const zone = load.zoneLost && !p.spare ? p.zoneShare : 1;
  const lookup = p.lookup * zone;
  const switched = !load.smsDown ? 0 : p.second ? (p.watch ? p.watchSwitch : p.manualSwitch) : Infinity;
  const channels = [
    { share: p.smsShare, rate: (load.smsDown ? p.secondRate : p.sms) * zone, from: switched, sent: 0 },
    { share: p.pushShare, rate: p.push * zone, from: 0, sent: 0 },
    { share: p.voiceShare, rate: p.voice * zone, from: 0, sent: 0 },
  ].filter((c) => c.share > 0);
  let ahead = p.lane ? 0 : load.routine;
  let found = 0;
  const out = [0];
  for (let t = 0; t < until; t++) {
    const work = lookup;
    const mail = Math.min(ahead, work);
    ahead -= mail;
    found = Math.min(load.people, found + work - mail);
    let missed = 1;
    for (const c of channels) {
      if (t >= c.from) c.sent = Math.min(found * c.share, c.sent + c.rate);
      missed *= 1 - c.sent / load.people;
    }
    out.push(1 - missed);
  }
  return out;
}

/** Seconds until the share is reached, or null when that takes more than an hour or cannot happen. */
export function reachedAfter(p: Platform, load: Load, share: number): number | null {
  const at = run(p, load).findIndex((v) => v >= share - 1e-9);
  return at < 0 ? null : at;
}

const WITHOUT: Record<Step, (p: Platform, l: Load) => [Platform, Load]> = {
  routine: (p, l) => [p, { ...l, routine: 0 }],
  lookup: (p, l) => [{ ...p, lookup: 1e9 }, l],
  sms: (p, l) => [{ ...p, sms: 1e9, secondRate: 1e9 }, l],
  voice: (p, l) => [{ ...p, voice: 1e9 }, l],
  outage: (p, l) => [p, { ...l, smsDown: false }],
  zone: (p, l) => [p, { ...l, zoneLost: false }],
};

/**
 * What holds the alert back. It is the trouble of the day when the promise holds without it, or when it costs at least half of the time.
 * Otherwise it is the step of our own that costs most: each is taken out of the way in turn.
 */
export function cause(p: Platform, load: Load, share: number, within: number): { step: Step; after: number | null } | null {
  const tryWithout = (step: Step) => ({ step, after: reachedAfter(...WITHOUT[step](p, load), share) });
  const now = reachedAfter(p, load, share) ?? Infinity;
  const trouble = (["routine", "outage", "zone"] as Step[]).map(tryWithout).find((x) => x.after !== null && (x.after <= within || 2 * x.after <= now));
  if (trouble) return trouble;
  const own = (["lookup", "sms", "voice"] as Step[]).map(tryWithout).filter((x) => (x.after ?? Infinity) < now);
  return own.sort((a, b) => a.after! - b.after!)[0] ?? null;
}
