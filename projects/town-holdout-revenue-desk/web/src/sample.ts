import type { Arm, Change, Dataset, Job, Row, Rules, Town } from "./types";

export const HOUSE: Rules = { confidence: 90, networkTowns: 900, minWin: 300000, fullAt: 80, unreadMax: 15, cardPercent: 2.9, cardFixed: 0.3, disputeFee: 15 };
export const SAMPLE_DAY = "7 December 2026";

const LISTING = "Featured listing", EVENT = "Promoted event", BUNDLE = "Listing and event bundle";
const MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"];
const START = 2;

const SAY: Record<Job, string[]> = {
  date: ["Sell tickets for our fall concert", "Get sign-ups for our 5k", "Fill the open mic on Friday", "Tickets for the school play", "Fundraiser for the fire hall", "People at our craft fair on Saturday"],
  steady: ["Steady calls all year", "Regular customers from around here", "Year-round bookings for lawn care", "Steady work for the crew", "New customers every month", "Regular bookings at the salon"],
  news: ["We moved to Main Street", "New owners, same kitchen", "We just opened on Elm", "Tell people about our new hours", "Grand opening of the bike shop", "We have moved across the bridge"],
};
/** Answers the plain wording rules cannot place. The last three do not say enough for anyone. */
export const VAGUE: [Job, string][] = [
  ["date", "Doors open at 7 and I want it packed"], ["date", "Bake sale for the marching band, two weeks out"], ["date", "Santa photos, two weekends only"],
  ["date", "Wine tasting, 40 seats to fill"], ["date", "One-time thing, the parade is next month"], ["date", "Closing the season with a harvest dinner"], ["date", "Yoga in the park on the 12th, need bodies"],
  ["steady", "Phone has been quiet since spring, need it to ring"], ["steady", "Keep my guys busy through winter"], ["steady", "Slow Tuesdays are killing us"], ["steady", "So folks think of us when a pipe bursts"], ["steady", "Want patients calling us and not the chain"],
  ["news", "Took over the old hardware store"], ["news", "Same place, different name now"], ["news", "Under new management since May"], ["news", "Switched to gluten free, nobody knows yet"], ["news", "We take walk-ins now"],
  ["steady", "Get our name out"], ["steady", "More eyeballs"], ["news", "Not sure, my sister said to try it"],
];

/** Small, fast, repeatable random numbers (mulberry32), so every visitor starts from the same files. */
function random(seed: number) {
  let a = seed;
  const next = () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const poisson = (mean: number) => { let n = 0; for (let p = next(); p > Math.exp(-mean); p *= next()) n++; return n; };
  return { next, poisson, pick: <T,>(list: T[]) => list[Math.floor(next() * list.length)] };
}

type ByJob = [date: number, steady: number, news: number];
interface Story {
  change: Change; price: number; seed: number; vague: number;
  /** In change towns, against the holdout. */
  signups: number; mix: ByJob; firstLeave: ByJob; leave: number;
  /** Extra monthly cancels among businesses already paying, where the newsletter is full. */
  crowding: number;
  /** Share of event buyers who swap their events for the tested product. */
  swap: number;
  /** Share of listing owners who move to the tested bundle. */
  move: number;
  refunds: number;
  leakTowns?: number; lateRefundsFrom?: string;
}

const JOBS: Job[] = ["date", "steady", "news"];
const MIX: ByJob = [0.25, 0.5, 0.25], FIRST: ByJob = [0.7, 0.1, 0.5];
const base = { billing: "monthly" as const, offerPrice: null, firstMonth: MONTHS[START], ask: "ship" as const };

export const STORIES: Story[] = [
  { change: { ...base, id: "first-month-9", name: "First month for $9", product: LISTING, offerPrice: 9, runCost: 0 }, price: 39, seed: 14, vague: 0.3, signups: 2.9, mix: [0.42, 0.36, 0.22], firstLeave: [0.92, 0.12, 0.55], leave: 0.08, crowding: 0.14, swap: 0.55, move: 0, refunds: 0.03, leakTowns: 2 },
  { change: { ...base, id: "flyer-to-listing", name: "AI writes the event from a flyer photo", product: EVENT, billing: "per event", runCost: 4 }, price: 24, seed: 22, vague: 0.08, signups: 2.3, mix: MIX, firstLeave: FIRST, leave: 0.08, crowding: 0, swap: 0, move: 0, refunds: 0.03 },
  { change: { ...base, id: "results-email", name: "AI monthly results email to listing owners", product: LISTING, runCost: 3, ask: "drop" }, price: 39, seed: 33, vague: 0.08, signups: 1, mix: MIX, firstLeave: [0.6, 0.07, 0.42], leave: 0.03, crowding: 0, swap: 0, move: 0, refunds: 0.03 },
  { change: { ...base, id: "bundle", name: "Listing and event bundle for $49", product: BUNDLE, runCost: 0 }, price: 49, seed: 44, vague: 0.08, signups: 1, mix: MIX, firstLeave: [0.7, 0.4, 0.6], leave: 0.08, crowding: 0, swap: 0.45, move: 0.3, refunds: 0.4, lateRefundsFrom: "2026-11-01" },
  { change: { ...base, id: "one-tap", name: "One-tap wallet checkout", product: LISTING, runCost: 1 }, price: 39, seed: 55, vague: 0.08, signups: 1.15, mix: MIX, firstLeave: FIRST, leave: 0.08, crowding: 0, swap: 0, move: 0, refunds: 0.03 },
];

const HEADS = ["Alder", "Birch", "Cedar", "Clay", "Dover", "Elk", "Fern", "Gray", "Hazel", "Iron", "Juniper", "Kettle", "Linden", "Maple", "North", "Otter", "Pine", "Quail", "Stone", "Willow"];
const TAILS = ["ford", "field", "brook", "ridge", "mere", "port", "haven", "dale", " Falls", " Mills", " Hollow", " Point", " Creek", " Landing", " Center", " Heights", " Junction", " Harbor", " Grove", " Crossing", "wood", "view", " Bluff", " Corners", " Bend", " Springs", " Valley", " Station", " Park", " Lake"];
const PAIRS = 60;

export function build(story: Story, no: number): { data: Dataset; late: Row[] } {
  const { change } = story;
  const r = random(story.seed), towns: Town[] = [], rows: Row[] = [], answers: Record<string, string> = {};
  let serial = 0, buyer = 0;
  const jobFrom = (mix: ByJob): Job => { const x = r.next(); return x < mix[0] ? "date" : x < mix[0] + mix[1] ? "steady" : "news"; };
  const enter = (job: Job) => {
    const id = `B${no}${String(++buyer).padStart(4, "0")}`;
    answers[id] = r.next() < story.vague ? r.pick(VAGUE.filter((v) => v[0] === job))[1] : r.pick(SAY[job]);
    return id;
  };
  const post = (town: string, business: string, product: string, month: number, day: number, dollars: number, refundRate = 0.03) => {
    const at = (d: number) => `${MONTHS[month]}-${String(d).padStart(2, "0")}`;
    const add = (type: Row["type"], d: number) => rows.push({ id: `${change.id}-${++serial}`, date: at(d), town, business, product, type, cents: dollars * 100 });
    add("charge", day);
    const x = r.next();
    if (x < refundRate) add("refund", Math.min(30, day + 1 + Math.floor(r.next() * 4))); else if (x > 0.997) add("dispute", 30);
  };

  for (let p = 0; p < PAIRS; p++) {
    const size = 1 + r.next() * 0.8, full = p % 5 < 2, fill = Math.round(full ? 86 + r.next() * 13 : 35 + r.next() * 35);
    (["change", "holdout"] as Arm[]).forEach((arm, a) => {
      const k = p * 2 + a + no * PAIRS * 2, on = arm === "change";
      const town = HEADS[k % 20] + TAILS[(Math.floor(k / 20) + (k % 20) * 7) % 30];
      towns.push({ town, pair: `${no + 1}${String(p + 1).padStart(2, "0")}`, arm, fill: Math.max(20, Math.min(100, fill + (on ? 1 : -1))) });
      const leaked = !on && p < (story.leakTowns ?? 0);

      const listing = (from: number, job: Job, product = LISTING, full$ = 39, firstLeave = FIRST, offer = full$) => {
        const id = enter(job), day = 1 + Math.floor(r.next() * 28), moveAt = on && r.next() < story.move ? START + Math.floor(r.next() * 4) : 99;
        for (let m = from; m < MONTHS.length; m++) {
          const moved = m >= moveAt && product === LISTING;
          post(town, id, moved ? change.product : product, m, day, moved ? story.price : m === from && from >= START ? offer : full$, moved || product === BUNDLE ? story.refunds : 0.03);
          if (moved) { if (r.next() < 0.3) break; continue; }
          const steadyLeave = on && m >= START && product === LISTING ? story.leave : 0.08;
          const crowd = on && full && m >= START && from < START ? story.crowding : 0;
          const leave = m === from && from >= START ? firstLeave[JOBS.indexOf(job)] : steadyLeave + crowd;
          if (r.next() < leave) break;
        }
      };
      for (let i = r.poisson(14 * size); i > 0; i--) listing(0, jobFrom([0.05, 0.85, 0.1]));
      for (let m = 0; m < MONTHS.length; m++) {
        const testing = on && m >= START && change.product === LISTING;
        const first = testing ? story.firstLeave : FIRST;
        const offered = m >= START && change.offerPrice !== null && (on || (leaked && m >= 4));
        for (let i = r.poisson(1.3 * size * (testing ? story.signups : 1)); i > 0; i--) listing(m, jobFrom(testing ? story.mix : MIX), LISTING, 39, first, offered ? change.offerPrice! : 39);
        if (on && m >= START && change.product === BUNDLE) for (let i = r.poisson(0.8 * size); i > 0; i--) listing(m, jobFrom(MIX), BUNDLE, 49, story.firstLeave);
      }
      // Event buyers: some come back most months, some come once.
      for (let i = r.poisson(6 * size); i > 0; i--) {
        const id = enter("date"), swapAt = on && r.next() < story.swap ? START + Math.floor(r.next() * 3) : 99, day = 1 + Math.floor(r.next() * 28);
        for (let m = 0; m < MONTHS.length; m++) {
          if (m < swapAt) { if (r.next() < 0.6) post(town, id, EVENT, m, day, 24); continue; }
          post(town, id, change.product, m, day, m === swapAt ? change.offerPrice ?? story.price : story.price, change.product === BUNDLE ? story.refunds : 0.03);
          if (r.next() < 0.6) break;
        }
      }
      for (let m = 0; m < MONTHS.length; m++) {
        const more = on && m >= START && change.product === EVENT ? story.signups : 1;
        for (let i = r.poisson(2.2 * size * more); i > 0; i--) {
          const id = enter(r.next() < 0.8 ? "date" : "news");
          for (let n = m; n < MONTHS.length; n++) { post(town, id, EVENT, n, 1 + Math.floor(r.next() * 28), 24); if (r.next() < 0.75) break; }
        }
      }
    });
  }
  const isLate = (x: Row) => x.type === "refund" && story.lateRefundsFrom !== undefined && x.date >= story.lateRefundsFrom;
  return { data: { change, towns, rows: rows.filter((x) => !isLate(x)), answers }, late: rows.filter(isLate) };
}

export const samples = (): { data: Dataset; late: Row[] }[] => STORIES.map(build);
