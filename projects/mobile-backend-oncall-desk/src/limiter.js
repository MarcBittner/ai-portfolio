export const TODAY = Object.freeze({
  device: { on: true, limit: 60, windowSec: 60 },
  range: { on: false, limit: 100, windowSec: 60, count: 'all', stops: 'everyone' },
  account: { on: true, limit: 100, windowSec: 60 },
});

export const RULE_LIMITS = { limit: [1, 1000], windowSec: [5, 180] };

export function cleanRules(input) {
  const rules = structuredClone(TODAY);
  if (input === undefined) return rules;
  if (!input || typeof input !== 'object') throw new RangeError('rules: an object is needed');
  for (const name of Object.keys(rules)) {
    const got = input[name];
    if (got === undefined) continue;
    if (!got || typeof got !== 'object') throw new RangeError(`${name}: an object is needed`);
    if (got.on !== undefined) rules[name].on = got.on === true;
    for (const [field, [lo, hi]] of Object.entries(RULE_LIMITS)) {
      if (got[field] === undefined) continue;
      const n = got[field];
      if (!Number.isInteger(n) || n < lo || n > hi) throw new RangeError(`${name}.${field}: a whole number from ${lo} to ${hi}`);
      rules[name][field] = n;
    }
  }
  const { count, stops } = input.range ?? {};
  if (count !== undefined) {
    if (count !== 'all' && count !== 'wrong') throw new RangeError('range.count: all or wrong');
    rules.range.count = count;
  }
  if (stops !== undefined) {
    if (stops !== 'everyone' && stops !== 'guests') throw new RangeError('range.stops: everyone or guests');
    rules.range.stops = stops;
  }
  return rules;
}

/** Sliding-window counters for one run. */
export class Limiter {
  #seen = new Map();
  constructor(rules) {
    this.rules = rules;
  }

  #count(key, now, windowSec) {
    let q = this.#seen.get(key);
    if (!q) this.#seen.set(key, (q = { at: [], head: 0 }));
    while (q.head < q.at.length && q.at[q.head] <= now - windowSec) q.head++;
    return q;
  }

  /** Returns the name of the rule that stops the request, or null. A stopped request still counts for its device and account. */
  check(q) {
    const { device, range, account } = this.rules;
    let stopped = null;
    const keyed = [['device', device, q.device], ['account', account, q.account]];
    for (const [name, rule, value] of keyed) {
      if (!rule.on || !value) continue;
      const w = this.#count(`${name}:${value}`, q.t, rule.windowSec);
      if (w.at.length - w.head >= rule.limit) stopped ??= name;
      w.at.push(q.t);
    }
    if (range.on) {
      const w = this.#count(`range:${q.card.slice(0, 6)}`, q.t, range.windowSec);
      const covered = range.stops === 'everyone' || !q.account;
      if (covered && w.at.length - w.head >= range.limit) stopped ??= 'range';
      if (range.count === 'all') w.at.push(q.t);
    }
    return stopped;
  }

  answered(q, known) {
    const { range } = this.rules;
    if (range.on && range.count === 'wrong' && !known) this.#count(`range:${q.card.slice(0, 6)}`, q.t, range.windowSec).at.push(q.t);
  }
}
