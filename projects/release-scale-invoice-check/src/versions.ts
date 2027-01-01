/** The change as the assistant wrote it, and the three repairs. */
import { readFileSync } from 'node:fs';

export const VERSIONS = [
  { id: 'written', file: 'BillWholeMonth', label: 'As written', about: 'One run reads every time entry not yet billed.', cost: 'Nothing to change, and that is the problem.' },
  { id: 'index', file: 'BillWholeMonthIndexed', label: 'Add an index', about: 'The query asks for an External ID field, which has an index.', cost: 'A small change, and it does help a slow screen. An index finds records faster. It does not change how many are read.' },
  { id: 'entries', file: 'BillWholeMonthByEntries', label: 'Portions of 2,000 time entries', about: 'A batch job, each portion with fresh limits.', cost: 'The usual pattern, and right where each record stands alone. An invoice does not: it adds up a whole matter.' },
  { id: 'matters', file: 'BillWholeMonthByMatter', label: 'Portions of 50 matters', about: 'A batch job that never cuts a matter in two.', cost: 'Depends on the biggest matters: 50 of them together must stay under the limit.' },
] as const;

export const sourceOf = (file: string) => readFileSync(new URL(`../force-app/main/default/classes/${file}.cls`, import.meta.url), 'utf8');
