import { generate, type Weather } from './generate.js';
import type { Fault } from './types.js';

export interface Release {
  id: number;
  fault: Fault;
  kind: string;
  weather: Weather;
}

const GOOD: [string, Omit<Weather, 'seed'>][] = [
  ['an ordinary afternoon', {}],
  ['a storm of bids that really came late', { lateStorm: true }],
  ['a slow front door', { slowDoor: true }],
  ['door clocks at the edge of 50 thousandths', { clocks: 'edge' }],
  ['bidders on slow phones', { slowPhones: true }],
];
const FAULTY: [Fault, string][] = [
  ['late-time', 'judged by the later time'],
  ['old-end', 'the 3 more minutes counted from the old end'],
  ['stale-step', 'the step compared with an old highest bid'],
];

/** 30 good releases and 30 faulty ones, each on an afternoon of its own. */
export function releases(): Release[] {
  return Array.from({ length: 60 }, (_, i) => {
    const seed = 1000 + i;
    if (i < 30) {
      const [kind, weather] = GOOD[i % GOOD.length]!;
      return { id: i + 1, fault: 'none', kind, weather: { seed, ...weather } };
    }
    const [fault, kind] = FAULTY[i % FAULTY.length]!;
    return { id: i + 1, fault, kind, weather: { seed } };
  });
}

export const dayOf = (r: Release) => generate(r.weather);
