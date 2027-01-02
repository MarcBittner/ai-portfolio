// What really happened. Only the generator's side and the count may read this; the watcher never does.
import { CLOCK_MARGIN, EXTEND, type Afternoon, type Ms } from './types.js';
import type { Run } from './run.js';

/** When the first answer was given that the true arrival times show to be wrong. */
export function firstWrongAnswer(day: Afternoon, run: Run): Ms | null {
  const sales = new Map(day.houses.map((h) => [h.id, { end: h.plannedEnd, next: h.opening, step: h.step }]));
  const answers = new Map(run.answers.map((a) => [a.id, a]));
  let first: Ms | null = null;
  for (const bid of day.bids) {
    const sale = sales.get(bid.house)!;
    const counts = bid.arrived <= sale.end && bid.amount >= sale.next;
    const clear = Math.abs(bid.arrived - sale.end) > CLOCK_MARGIN;
    const answer = answers.get(bid.id)!;
    if (clear && answer.accepted !== counts && (first === null || answer.answeredAt < first)) first = answer.answeredAt;
    if (counts) {
      sale.end = Math.max(sale.end, bid.arrived + EXTEND);
      sale.next = bid.amount + sale.step;
    }
  }
  return first;
}
