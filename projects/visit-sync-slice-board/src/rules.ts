export const SITES = [
  { id: "mesa", name: "Mesa Community Health", pilot: true },
  { id: "river", name: "Riverside Family Clinic", pilot: false },
  { id: "harbor", name: "Harbor Mobile Unit", pilot: false },
  { id: "north", name: "Northfield Research Site", pilot: false },
] as const;

const SEED = 8;

export type Kind = "booked" | "moved" | "cancelled";
export type SiteEvent = {
  eventId: string;
  site: string;
  visit: string;
  participant: string;
  kind: Kind;
  version: number;
  day: number | null;
  windowFrom: number;
  windowTo: number;
  manual: boolean;
};

export type SliceId = "bookings" | "changes" | "window" | "writeback";
export type Scope = "none" | "pilot" | "all";
export type Ordering = "arrival" | "version";
export type Decision = "keep" | "stop" | null;
export type Slice = {
  id: SliceId;
  title: string;
  question: string;
  stage: "discovery" | "delivery";
  done: { text: string; checked: boolean }[];
  metric: string;
  target: number;
  atLeast: boolean;
  scope: Scope;
  ordering: Ordering;
  decision: Decision;
  promised: string;
  forecast: string;
};

export class Refused extends Error {
  code: string;
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

/** Events in the order the site's feed delivers them, repeats and late arrivals included. */
export function sampleEvents(start = SEED): SiteEvent[] {
  let seed = start;
  const rand = () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const queue: { at: number; e: SiteEvent }[] = [];
  for (let i = 0; i < 160; i++) {
    const site = SITES[i % SITES.length].id;
    const windowFrom = 5 + Math.floor(rand() * 30);
    const windowTo = windowFrom + 6;
    const inWindow = () => windowFrom + Math.floor(rand() * 7);
    const base = {
      site,
      visit: `V-${2000 + i}`,
      participant: `P-${1000 + (i % 70)}`,
      windowFrom,
      windowTo,
    };
    const event = (version: number, kind: Kind, day: number | null): SiteEvent => ({
      ...base,
      eventId: `${base.visit}-${version}`,
      kind,
      version,
      day,
      manual: version === 1 && rand() < 0.62,
    });
    const at = i + rand();
    queue.push({ at, e: event(1, "booked", inWindow()) });
    const roll = rand();
    if (roll < 0.3) {
      const late = rand() < 0.14;
      const day = late ? windowTo + 2 + Math.floor(rand() * 5) : inWindow();
      queue.push({ at: at + 200, e: event(2, "moved", day) });
      if (rand() < 0.35) {
        const next = event(3, "moved", rand() < 0.3 ? windowTo + 3 : inWindow());
        // A retried older message can land after the newer one.
        queue.push({ at: at + (rand() < 0.55 ? 190 : 260), e: next });
      }
    } else if (roll < 0.4) {
      queue.push({ at: at + 220, e: event(2, "cancelled", null) });
    }
  }
  const out = queue.sort((a, b) => a.at - b.at).map((q) => q.e);
  return out.flatMap((e, i) => (i % 17 === 0 ? [e, e] : [e]));
}

type Row = { day: number | null; version: number };

export type VisitRow = {
  visit: string;
  participant: string;
  site: string;
  siteDay: number | null;
  studyDay: number | null | undefined;
  windowFrom: number;
  windowTo: number;
  problem: "missing" | "wrong_day" | "cancelled_still_listed" | "unflagged" | null;
  flagged: boolean;
};

const inScope = (scope: Scope, site: string) =>
  scope === "all" || (scope === "pilot" && SITES.some((s) => s.id === site && s.pilot));

/** What the study record holds for each visit, given which slices are live at that visit's site. */
export function project(events: SiteEvent[], slices: Slice[]): VisitRow[] {
  const by = Object.fromEntries(slices.map((s) => [s.id, s])) as Record<SliceId, Slice>;
  const truth = new Map<string, SiteEvent>();
  const study = new Map<string, Row>();
  const seen = new Set<string>();
  for (const e of events) {
    const latest = truth.get(e.visit);
    if (!latest || e.version > latest.version) truth.set(e.visit, e);
    if (seen.has(e.eventId)) continue;
    seen.add(e.eventId);
    if (e.kind === "booked") {
      const synced = inScope(by.bookings.scope, e.site);
      const current = study.get(e.visit);
      if ((synced || e.manual) && !current) study.set(e.visit, { day: e.day, version: e.version });
    } else if (inScope(by.changes.scope, e.site)) {
      const current = study.get(e.visit);
      if (by.changes.ordering === "version" && current && current.version > e.version) continue;
      study.set(e.visit, { day: e.day, version: e.version });
    }
  }
  return [...truth.values()].map((t) => {
    const s = study.get(t.visit);
    const outside = t.day !== null && (t.day < t.windowFrom || t.day > t.windowTo);
    const studyOutside = !!s && s.day !== null && (s.day < t.windowFrom || s.day > t.windowTo);
    const flagged = inScope(by.window.scope, t.site) && studyOutside;
    let problem: VisitRow["problem"] = null;
    if (t.day === null) problem = s && s.day !== null ? "cancelled_still_listed" : null;
    else if (!s) problem = "missing";
    else if (s.day !== t.day) problem = "wrong_day";
    else if (outside && !flagged) problem = "unflagged";
    return {
      visit: t.visit,
      participant: t.participant,
      site: t.site,
      siteDay: t.day,
      studyDay: s ? s.day : undefined,
      windowFrom: t.windowFrom,
      windowTo: t.windowTo,
      problem,
      flagged,
    };
  });
}

const pct = (n: number, d: number) => (d === 0 ? 0 : Math.round((1000 * n) / d) / 10);

/** Each slice is judged on the sites it is live at; before release, on all sites as the baseline. */
export function measure(events: SiteEvent[], slices: Slice[], id: SliceId): number {
  const slice = slices.find((s) => s.id === id)!;
  if (id === "writeback") return 1;
  const rows = project(events, slices).filter((r) => slice.scope === "none" || inScope(slice.scope, r.site));
  const booked = rows.filter((r) => r.siteDay !== null);
  if (id === "bookings") return pct(booked.filter((r) => r.studyDay !== undefined).length, booked.length);
  if (id === "changes") {
    const listed = rows.filter((r) => r.studyDay !== undefined && r.studyDay !== null);
    return pct(listed.filter((r) => r.siteDay !== r.studyDay).length, listed.length);
  }
  const outside = booked.filter((r) => r.siteDay! < r.windowFrom || r.siteDay! > r.windowTo);
  return pct(outside.filter((r) => r.flagged).length, outside.length);
}

export const meets = (slice: Slice, value: number) => (slice.atLeast ? value >= slice.target : value <= slice.target);

export function sampleSlices(): Slice[] {
  const done = (...texts: [string, boolean][]) => texts.map(([text, checked]) => ({ text, checked }));
  const base = { scope: "none" as Scope, ordering: "arrival" as Ordering, decision: null as Decision };
  return [
    {
      ...base,
      id: "bookings",
      title: "1. New bookings reach the study record",
      question: "Can coordinators stop typing each booking a second time?",
      stage: "delivery",
      done: done(["A booking made at the site appears without retyping", true], ["A repeated message creates no second visit", true]),
      metric: "Site bookings present in the study record (%)",
      target: 95,
      atLeast: true,
      scope: "all",
      decision: "keep",
      promised: "Oct 9",
      forecast: "Oct 9",
    },
    {
      ...base,
      id: "changes",
      title: "2. Moves and cancellations follow",
      question: "Will the study record stop showing visits that moved or were cancelled?",
      stage: "delivery",
      done: done(
        ["A moved visit shows the new day", true],
        ["A cancelled visit leaves the upcoming list", true],
        ["The pilot site coordinator has seen it on their own visits", false],
      ),
      metric: "Listed visits showing the wrong day (%)",
      target: 2,
      atLeast: false,
      promised: "Nov 6",
      forecast: "Nov 13",
    },
    {
      ...base,
      id: "window",
      title: "3. Warn when a visit falls outside its window",
      question: "Can a coordinator fix an out-of-window booking before the visit day?",
      stage: "delivery",
      done: done(["Out-of-window bookings carry a warning", false], ["The warning names the allowed days", false]),
      metric: "Out-of-window bookings that are flagged (%)",
      target: 95,
      atLeast: true,
      promised: "Dec 4",
      forecast: "Dec 4",
    },
    {
      ...base,
      id: "writeback",
      title: "4. Write bookings back into the site calendar",
      question: "Do sites want the study platform to change their calendar at all?",
      stage: "discovery",
      done: done(["Four site coordinators tried a clickable prototype", true], ["Each site said whether it would allow writes", true]),
      metric: "Sites that would allow writes (of 4)",
      target: 3,
      atLeast: true,
      promised: "no date yet",
      forecast: "no date yet",
    },
  ];
}

export type Action =
  | { type: "check"; index: number; checked: boolean }
  | { type: "target"; target: number }
  | { type: "release"; scope: "pilot" | "all" }
  | { type: "order_by_version" }
  | { type: "decide"; decision: "keep" | "stop"; reason: string };

const NEEDS: Partial<Record<SliceId, SliceId>> = { changes: "bookings", window: "changes" };

export function apply(events: SiteEvent[], slices: Slice[], id: SliceId, a: Action): { slices: Slice[]; log: string | null } {
  const next = structuredClone(slices);
  const s = next.find((x) => x.id === id);
  if (!s) throw new Refused("unknown_slice", "No such slice.");
  if (s.decision === "stop") throw new Refused("stopped", "This slice was stopped.");
  const name = s.title.slice(3);
  if (a.type === "check") {
    if (!s.done[a.index]) throw new Refused("bad_request", "No such check.");
    if (s.scope !== "none" && !a.checked) throw new Refused("released", "It is already released. Done cannot be undone.");
    s.done[a.index].checked = !!a.checked;
    return { slices: next, log: null };
  }
  if (a.type === "target") {
    if (s.scope !== "none") throw new Refused("target_locked", "The target was set before release and is now locked.");
    if (!Number.isFinite(a.target) || a.target < 0 || a.target > 100) throw new Refused("bad_request", "Target must be 0 to 100.");
    s.target = a.target;
    return { slices: next, log: `${name}: success target set to ${a.target}.` };
  }
  if (a.type === "release") {
    if (id === "writeback") throw new Refused("discovery_only", "Still in discovery. Nothing to release.");
    if (a.scope !== "pilot" && a.scope !== "all") throw new Refused("bad_request", "Release to pilot or all.");
    if (s.done.some((d) => !d.checked)) throw new Refused("not_done", "Some done checks are still open.");
    const need = NEEDS[id];
    if (need && next.find((x) => x.id === need)!.scope === "none")
      throw new Refused("needs_earlier_slice", "Release the slice before this one first.");
    if (a.scope === "all") {
      if (s.scope !== "pilot") throw new Refused("pilot_first", "Release to the pilot site first.");
      if (!meets(s, measure(events, next, id))) throw new Refused("target_missed", "The pilot misses its target.");
      if (need && next.find((x) => x.id === need)!.scope !== "all")
        throw new Refused("needs_earlier_slice", "The slice before this one is not at every site yet.");
    } else if (s.scope !== "none") throw new Refused("already_released", "Already released.");
    s.scope = a.scope;
    return { slices: next, log: `${name}: released to ${a.scope === "pilot" ? "the pilot site" : "all four sites"}.` };
  }
  if (a.type === "order_by_version") {
    if (id !== "changes" || s.scope === "none") throw new Refused("not_released", "Nothing to change yet.");
    s.ordering = "version";
    return {
      slices: next,
      log: `${name}: apply changes by the site's version number, not arrival order. Late messages can no longer undo newer ones.`,
    };
  }
  if (a.type === "decide") {
    const reason = String(a.reason ?? "").trim().slice(0, 200);
    if (!reason) throw new Refused("reason_required", "Write one line saying why.");
    if (a.decision === "keep") {
      if (s.scope !== "all") throw new Refused("not_released", "Keep is decided after release to every site.");
      if (!meets(s, measure(events, next, id))) throw new Refused("target_missed", "It misses its target. Change it or stop it.");
    } else if (a.decision !== "stop") throw new Refused("bad_request", "Decide keep or stop.");
    else if (s.scope !== "none") throw new Refused("released", "Released slices are changed, not stopped, in this demo.");
    s.decision = a.decision;
    return { slices: next, log: `${name}: ${a.decision}. ${reason}` };
  }
  throw new Refused("bad_request", "Unknown action.");
}

export function update(events: SiteEvent[], slices: Slice[]): string {
  const lines = ["Visit scheduling sync, update for product and engineering leads", ""];
  for (const s of slices) {
    const value = measure(events, slices, s.id);
    const state =
      s.decision === "stop" ? "Stopped" :
      s.decision === "keep" ? "Kept" :
      s.stage === "discovery" ? "Still learning" :
      s.scope === "all" ? "Live at all sites, not yet decided" :
      s.scope === "pilot" ? "In pilot" : "Building";
    const slip = s.forecast !== s.promised && s.stage === "delivery" && !s.decision ? ` Date moved from ${s.promised} to ${s.forecast}.` : "";
    const result = s.id === "writeback"
      ? `1 of 4 sites would allow writes, target ${s.target}.`
      : s.scope === "none"
        ? `Not released. Today's baseline: ${value}%, target ${s.atLeast ? "at least" : "at most"} ${s.target}%.`
        : `Measured ${value}%, target ${s.atLeast ? "at least" : "at most"} ${s.target}% (${meets(s, value) ? "met" : "missed"}).`;
    lines.push(`${s.title}`, `${state}. ${result}${slip}`, "");
  }
  return lines.join("\n").trim();
}
