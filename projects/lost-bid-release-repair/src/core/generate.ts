import { rng } from './rng.js';
import { EXTEND, START, type Afternoon, type House, type Ms, type ScriptBid } from './types.js';

export interface Weather {
  seed: number;
  /** Many bids that really came after the end. */
  lateStorm?: boolean;
  /** Front door clocks as far apart as they may be. */
  clocks?: 'edge';
  /** Bidders who pressed in time but whose bid arrived after the end. */
  slowPhones?: boolean;
  slowDoor?: boolean;
}

const STREETS = ['Alder Court', 'Bramble Way', 'Cinder Lane', 'Dovetail Road', 'Elmstead Close', 'Fennel Drive', 'Gorse Hill', 'Harebell Street'];
const RUSH_MINUTES = [25, 25, 25, 25, 60, 90, 120, 150];

export function generate(w: Weather): Afternoon {
  const random = rng(w.seed);
  const int = (low: number, high: number) => low + Math.floor(random() * (high - low + 1));
  const houses: House[] = [];
  const bids: Omit<ScriptBid, 'id' | 'machine'>[] = [];

  for (let id = 1; id <= 160; id++) {
    const opening = int(12, 90) * 5_000;
    const step = opening < 150_000 ? 1_000 : opening < 300_000 ? 2_500 : 5_000;
    const minute = random() < 0.75 ? RUSH_MINUTES[int(0, RUSH_MINUTES.length - 1)]! : int(5, 180);
    const house: House = {
      id,
      address: `${12 + Math.floor((id - 1) / STREETS.length) * 2} ${STREETS[(id - 1) % STREETS.length]}`,
      opening,
      step,
      reserve: opening + int(6, 18) * step,
      plannedEnd: START + minute * 60_000,
    };
    houses.push(house);

    const interested = Array.from({ length: int(2, 5) }, () => int(1, 600));
    let end = house.plannedEnd;
    let highest = opening - step;
    let leader = 0;
    let last = START;
    const other = () => {
      const pool = interested.filter((b) => b !== leader);
      return pool.length ? pool[int(0, pool.length - 1)]! : leader + 1;
    };
    const press = (bidder: number, at: Ms, amount: number) => bids.push({ house: id, bidder, arrived: at, amount });
    const count = (bidder: number, at: Ms) => {
      highest += step * (random() < 0.85 ? 1 : 2);
      leader = bidder;
      last = at;
      end = Math.max(end, at + EXTEND);
      press(bidder, at, highest);
    };

    const quiet = house.plannedEnd - 5 * 60_000 - START;
    if (quiet > 0) {
      const early = Array.from({ length: int(4, 10) }, () => START + int(1_000, quiet)).sort((a, b) => a - b);
      for (const at of early) count(other(), at);
    }
    count(other(), house.plannedEnd - (random() < 0.75 ? int(200, 7_000) : int(9_000, 150_000)));
    for (let n = 0; n < 40 && random() < 0.72; n++) {
      const close = random() < 0.65;
      const at = Math.max(last + int(700, 4_000), end - (close ? int(200, 6_000) : int(6_000, 170_000)));
      if (at > end) break;
      const bidder = other();
      const before = highest;
      count(bidder, at);
      // Somebody pressed the same amount a moment later and is below the step.
      if (random() < 0.08) press(other(), at + int(200, 2_500), before + step);
      // A bidder who cut it fine often presses again to be sure.
      if (close && random() < 0.5) count(bidder, at + int(300, 2_500));
      else if (close && random() < 0.3) count(other(), at + int(300, 2_500));
    }
    const late = w.lateStorm ? int(5, 12) : int(0, 2);
    for (let i = 0; i < late; i++) press(other(), end + int(300, 30_000), highest + step);
    if (w.slowPhones) for (let i = int(1, 3); i > 0; i--) press(other(), end + int(150, 2_500), highest + step);
  }

  bids.sort((a, b) => a.arrived - b.arrived || a.house - b.house);
  const offset = () => int(-25, 25);
  return {
    houses,
    bids: bids.map((b, i) => ({ ...b, id: i + 1, machine: int(0, 3) })),
    clocks: w.clocks === 'edge' ? [-25, 25, -25, 25] : [offset(), offset(), offset(), offset()],
    doorSlow: w.slowDoor ? 900 : 0,
  };
}
