const SKILLS = ["stocking", "cashier", "merchandising", "audit"];
const KM = 30;

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Worker response to an offer is a fixed function of (seed, shift, worker), so two
// strategies facing the same market see the same worker behaviour.
function draw(seed, a, b, salt) {
  let h = (seed ^ Math.imul(a + 1, 0x9e3779b1) ^ Math.imul(b + 1, 0x85ebca6b) ^ Math.imul(salt + 1, 0xc2b2ae35)) >>> 0;
  h = Math.imul(h ^ (h >>> 16), 0x45d9f3b) >>> 0;
  h = Math.imul(h ^ (h >>> 16), 0x45d9f3b) >>> 0;
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export function makeMarket({ seed = 7, workers = 400, shifts = 260 } = {}) {
  const rnd = mulberry32(seed);
  const W = [];
  for (let i = 0; i < workers; i++) {
    const n = 1 + Math.floor(rnd() * 2);
    const skills = new Set();
    while (skills.size < n) skills.add(SKILLS[Math.floor(rnd() * SKILLS.length)]);
    W.push({
      id: i,
      x: rnd() * KM,
      y: rnd() * KM,
      skills: [...skills],
      reliability: 0.55 + rnd() * 0.43,
      eagerness: 0.15 + rnd() * 0.65,
    });
  }
  const S = [];
  for (let i = 0; i < shifts; i++) {
    S.push({
      id: i,
      x: rnd() * KM,
      y: rnd() * KM,
      skill: SKILLS[Math.floor(rnd() * SKILLS.length)],
      start: 6 + Math.floor(rnd() * 14),
      pay: 15 + Math.floor(rnd() * 11),
    });
  }
  S.sort((a, b) => a.start - b.start || a.id - b.id);
  return { seed, workers: W, shifts: S };
}

const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

export function acceptProbability(worker, shift, offersToday) {
  const near = Math.exp(-dist(worker, shift) / 9);
  const pay = Math.min(1.25, 0.6 + (shift.pay - 15) / 18);
  const fatigue = Math.pow(0.82, offersToday);
  return Math.min(0.95, worker.eagerness * 1.6 * near * pay * fatigue);
}

export const STRATEGIES = {
  baseline: { name: "baseline", waveSize: 6, waves: 1, reliabilityWeight: 0, offerCap: 99 },
  tuned: { name: "tuned", waveSize: 3, waves: 3, reliabilityWeight: 0.6, offerCap: 4 },
};

export function runDispatch(market, config) {
  const cfg = { ...STRATEGIES.baseline, ...config };
  const offers = new Array(market.workers.length).fill(0);
  const busy = market.workers.map(() => new Set());
  let filled = 0, shows = 0, totalOffers = 0, waveSum = 0, filledShifts = 0;
  const unfilled = [];

  for (const shift of market.shifts) {
    const eligible = market.workers.filter(
      (w) => w.skills.includes(shift.skill) && !busy[w.id].has(shift.start) && offers[w.id] < cfg.offerCap,
    );
    const scored = eligible.map((w) => {
      const p = acceptProbability(w, shift, offers[w.id]);
      const score = cfg.reliabilityWeight > 0 ? p * (1 - cfg.reliabilityWeight + cfg.reliabilityWeight * w.reliability * 1.4) : -dist(w, shift);
      return { w, p, score };
    }).sort((a, b) => b.score - a.score || a.w.id - b.w.id);

    let taker = null;
    let wave = 0;
    for (let k = 0; k < cfg.waves && !taker; k++) {
      const batch = scored.slice(k * cfg.waveSize, (k + 1) * cfg.waveSize);
      if (!batch.length) break;
      wave = k + 1;
      for (const c of batch) {
        offers[c.w.id]++;
        totalOffers++;
        if (!taker && draw(market.seed, shift.id, c.w.id, 1) < c.p) taker = c.w;
      }
    }
    if (taker) {
      filled++;
      busy[taker.id].add(shift.start);
      waveSum += wave;
      if (draw(market.seed, shift.id, taker.id, 2) < taker.reliability) {
        shows++;
        filledShifts++;
      } else unfilled.push(shift.id);
    } else unfilled.push(shift.id);
  }

  const n = market.shifts.length;
  const noShows = filled - shows;
  return {
    config: cfg,
    shifts: n,
    accepted: filled,
    covered: filledShifts,
    fillRate: filledShifts / n,
    noShowRate: filled ? noShows / filled : 0,
    offersPerCovered: filledShifts ? totalOffers / filledShifts : 0,
    totalOffers,
    maxOffersPerWorker: Math.max(0, ...offers),
    avgWaves: filled ? waveSum / filled : 0,
  };
}

export function sweepSeeds(config, seeds = [1, 2, 3, 4, 5, 6, 7, 8]) {
  let b = 0, t = 0;
  for (const seed of seeds) {
    const m = makeMarket({ seed });
    b += runDispatch(m, STRATEGIES.baseline).fillRate;
    t += runDispatch(m, config).fillRate;
  }
  return { baseline: b / seeds.length, candidate: t / seeds.length, seeds: seeds.length };
}

export const GUARDRAILS = [
  { id: "lift", text: "Fill rate beats the baseline by at least 3 points on average over 8 other markets", check: (r, s) => s.candidate - s.baseline >= 0.03 },
  { id: "noshow", text: "No-show rate is no worse than baseline + 2 points", check: (r, s, base) => r.noShowRate <= base.noShowRate + 0.02 },
  { id: "fatigue", text: "No worker receives more than 5 offers a day", check: (r) => r.maxOffersPerWorker <= 5 },
  { id: "cost", text: "Offers sent per covered shift do not rise above baseline", check: (r, s, base) => r.offersPerCovered <= base.offersPerCovered },
];

export function review(result, sweep, base) {
  const checks = GUARDRAILS.map((g) => ({ id: g.id, text: g.text, pass: !!g.check(result, sweep, base) }));
  return { checks, ready: checks.every((c) => c.pass) };
}
