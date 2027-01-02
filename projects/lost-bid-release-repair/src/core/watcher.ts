// Deliberately its own few lines: it must not share a mistake with either version of the bid service.
import { CLOCK_MARGIN, EXTEND, type Answer, type DoorEntry, type Finding, type House } from './types.js';

export function judgeHouse(house: House, entries: readonly DoorEntry[], answers: ReadonlyMap<number, Answer>): Finding[] {
  const found: Finding[] = [];
  const inOrder = [...entries].sort((a, b) => a.stamp - b.stamp || a.id - b.id);
  let end = house.plannedEnd;
  let highest: number | null = null;
  inOrder.forEach((entry, i) => {
    const answer = answers.get(entry.id);
    const margin = entry.stamp - end;
    const enough = entry.amount >= (highest === null ? house.opening : highest + house.step);
    const onTheLine = enough && Math.abs(margin) <= CLOCK_MARGIN;
    let counts = enough && margin <= 0;
    if (answer) {
      const differs = answer.accepted !== counts;
      // Two bids this close may have reached us in the other order.
      const neighbour = [inOrder[i - 1], inOrder[i + 1]].some((n) => n && Math.abs(n.stamp - entry.stamp) <= CLOCK_MARGIN);
      if (onTheLine || (differs && neighbour)) {
        found.push({ bid: entry.id, house: house.id, kind: 'unsure' });
        counts = answer.accepted;
      } else if (differs) {
        const kind = counts ? 'refused' : margin > 0 ? 'taken-late' : 'taken-low';
        found.push({ bid: entry.id, house: house.id, kind });
      }
    }
    if (counts) {
      highest = entry.amount;
      end = Math.max(end, entry.stamp + EXTEND);
    }
  });
  return found;
}
