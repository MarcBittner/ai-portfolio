import { type Answers, type Judgement } from './judge';
import { type Files, PAGE, RESOLVER, ROUTE, SCHEMA, TESTS, firstRound, goodPage, goodResolver, goodRoute, goodSchema, secondPage } from './sample';

export interface Reply { files: Files; note: string; changed: string[] }

/** The plain answer when no model is there: a recorded version of each file at fault, never a file that passed its checks. */
export function recordedReply(files: Files, judged: Judgement, answers: Answers): Reply {
  const next = { ...files };
  const calendar = answers.calendar === 'open' ? judged.rules.calendar : answers.calendar;
  const faults = new Set(judged.broken ? [judged.broken.file] : judged.findings.map((f) => f.file));
  // The key and the tag are two ends of one thing, so a stale price brings both files back.
  if (faults.has(ROUTE)) faults.add(PAGE);

  if (faults.has(PAGE)) next[PAGE] = files[PAGE] === firstRound[PAGE] ? secondPage : goodPage(calendar);
  if (faults.has(ROUTE)) next[ROUTE] = goodRoute;
  if (faults.has(SCHEMA)) next[SCHEMA] = goodSchema;
  if (faults.has(TESTS)) next[TESTS] = firstRound[TESTS]!;
  if (faults.has(RESOLVER)) next[RESOLVER] = goodResolver(judged.rules.lastDay, calendar, judged.rules.higherContract);

  const changed = Object.keys(next).filter((path) => next[path] !== files[path]);
  return { files: next, changed, note: `All points are fixed and the tests pass. Changed: ${changed.join(', ') || 'nothing'}.` };
}
