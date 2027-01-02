// The one page that is kept: made from the run and from nothing else.
import { firstWrong } from './recordTimes.js';
import { clock, plural } from './time.js';
import { START } from './types.js';
import type { Played } from './view.js';
import { WORD } from './view.js';

export const RELEASE_DAY = 'March 9, 2027';
export const PLAN_OWNER = 'Sales desk lead, Morgan Tilley (made up)';

export function record(p: Played): string {
  const { view, run, repairs } = p;
  const { first, last } = firstWrong(p);
  const stopped = run.stoppedAt!;
  const lines = [
    '# What happened in the afternoon auctions',
    '',
    `Made-up marketplace, made-up day: ${RELEASE_DAY}. Nothing here was really sent.`,
    '',
    `A new version of the bid service handled a small part of the bids and answered some of them wrongly, with no error and no delay alarm. It was stopped at ${clock(stopped)}; the sales below need the action listed.`,
    '',
    '## Times',
    '',
    '| What | When |',
    '|---|---|',
    `| Release began | ${clock(START, true)} |`,
    `| First wrong answer | ${first === null ? 'none' : clock(first, true)} |`,
    `| Fault seen | ${clock(run.seenAt!, true)} |`,
    `| Stopped | ${clock(stopped, true)} |`,
    `| Last wrong answer | ${last === null ? 'none' : clock(last, true)} |`,
    '',
    '## Houses and bids',
    '',
    `${plural(view.houses, 'house')}, ${view.bids} bids. ${plural(view.lostBids, 'bid')} wrongly refused on ${plural(view.lostHouses, 'house')}.`,
    view.held,
    view.after,
    '',
    '## Decided for each house',
    '',
    ...repairs.sales.map(
      (s) => `- **${s.address}: ${WORD[s.outcome]}.** ${s.reason}${s.role ? ` Owner: ${s.role}. Question: ${s.question}` : ''}`,
    ),
    '',
    '## Cause',
    '',
    'The new version took each bid into a queue and judged it by the time a worker picked it up, not by the time it reached the front door. When many auctions ended at once the wait grew to seconds.',
    '',
    '## Follow-ups',
    '',
    '| Follow-up | Owner (made-up name) | Date |',
    '|---|---|---|',
    '| Carry the front door time through the queue | Platform engineer, Robin Vasquill | March 12, 2027 |',
    '| Keep the test that fails on version 2, and make it run on every release | Bidding team lead, Sam Okerby | March 16, 2027 |',
    '',
    'This record names no person as the cause.',
    '',
  ];
  return lines.join('\n');
}
