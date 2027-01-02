import { EXTEND, type Afternoon, type House, type ScriptBid } from '../src/core/types.js';

export const T = 13 * 3_600_000 + 600_000;

export function house(id: number, over: Partial<House> = {}): House {
  return { id, address: `${id} Test Court`, opening: 100_000, step: 5_000, reserve: 0, plannedEnd: T, ...over };
}

export function afternoon(houses: House[], bids: Omit<ScriptBid, 'id' | 'machine'>[]): Afternoon {
  return {
    houses,
    bids: [...bids].sort((a, b) => a.arrived - b.arrived).map((b, i) => ({ ...b, id: i + 1, machine: 0 })),
    clocks: [0],
    doorSlow: 0,
  };
}

export const MIN3 = EXTEND;
