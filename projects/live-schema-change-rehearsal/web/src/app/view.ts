import type { Options, QueryResult, Result, Step, TableWork } from './types';

export type Tone = 'good' | 'wait' | 'bad' | 'quiet';
export interface Cell { text: string; tone: Tone; }

export function time(seconds: number): string {
  if (seconds < 0.05) return '0 s';
  if (seconds < 10) return `${trim(seconds)} s`;
  if (seconds < 120) return `${Math.round(seconds)} s`;
  if (seconds < 7200) return `${trim(seconds / 60)} min`;
  return `${trim(seconds / 3600)} h`;
}

const trim = (n: number) => String(Math.round(n * 10) / 10);
export const count = (n: number) => n.toLocaleString('en-US');

/** Seconds from this step to COMMIT: how long its locks are really held. */
export function heldFor(step: Step, steps: Step[]): number {
  return steps.filter(s => s.unit === step.unit && s.index >= step.index).reduce((sum, s) => sum + s.estimatedSeconds, 0);
}

export function versionCell(step: Step, steps: Step[], which: 'old' | 'new', options: Options): Cell {
  if (step.error) return { text: 'stopped', tone: 'quiet' };
  const window = options.mode === 'window';
  const running = !window && (which === 'old' ? !step.afterRollout : step.afterRollout);
  const results = step[which];
  const broken = results.filter(q => !q.ok).length;
  if (which === 'old' && step.afterRollout) return { text: broken || step.hidesNewWrites ? 'cannot come back' : 'gone', tone: 'quiet' };
  if (which === 'new' && !step.afterRollout) return broken ? { text: 'not ready yet', tone: 'quiet' } : { text: 'ready', tone: 'good' };
  if (which === 'old' && window) return { text: broken ? 'cannot come back' : 'stopped', tone: 'quiet' };
  if (broken) return { text: `${broken} of ${results.length} break`, tone: 'bad' };
  const held = heldFor(step, steps);
  if (running && step.blocked.length && held > options.maxBlockSeconds) {
    return { text: `${step.blocked.length} of ${results.length} wait ${time(held)}`, tone: 'bad' };
  }
  if (running && step.locksRows && held > options.maxBlockSeconds) return { text: `writes wait ${time(held)}`, tone: 'bad' };
  if (running && step.blocked.length) return { text: 'brief pause', tone: 'wait' };
  return { text: 'keeps working', tone: 'good' };
}

const LOCKS: Record<string, string> = {
  RowShareLock: 'ROW SHARE', RowExclusiveLock: 'ROW EXCLUSIVE', ShareUpdateExclusiveLock: 'SHARE UPDATE EXCLUSIVE',
  ShareLock: 'SHARE', ShareRowExclusiveLock: 'SHARE ROW EXCLUSIVE', ExclusiveLock: 'EXCLUSIVE', AccessExclusiveLock: 'ACCESS EXCLUSIVE',
};
const ORDER = Object.keys(LOCKS);

export function strongestLock(step: Step): string {
  const top = [...step.locks].sort((a, b) => ORDER.indexOf(b.mode) - ORDER.indexOf(a.mode))[0];
  return top ? LOCKS[top.mode] ?? top.mode : 'none';
}

export function lockLines(step: Step): string[] {
  return step.locks.map(l => `${LOCKS[l.mode] ?? l.mode} on ${l.table}`);
}

/** The arithmetic behind an estimate, so a reader can check it. */
export function estimateLine(work: TableWork, options: Options): string | null {
  const rows = work.written || work.read;
  if (!rows || !work.rehearsalRows) return null;
  const production = options.rows[work.table] ?? work.rehearsalRows;
  const scaled = Math.round(rows * production / work.rehearsalRows);
  const speed = work.written ? options.writeRowsPerSecond : options.scanRowsPerSecond;
  return `${work.table}: ${work.written ? 'wrote' : 'read'} ${count(rows)} of ${count(work.rehearsalRows)} rehearsal rows, so ${count(scaled)} in production ÷ ${count(speed)} per second = ${time(scaled / speed)}`;
}

export function firstLine(sql: string): string {
  const flat = sql.replace(/\s+/g, ' ');
  const update = /^DO\b.*?\b(UPDATE\s.+?)(;|$)/i.exec(flat);
  if (update && /\bCOMMIT\b/i.test(flat)) return `Batches: ${update[1]}`;
  const fn = /^CREATE (?:OR REPLACE )?FUNCTION (\S+?)\(/i.exec(flat);
  return fn ? `CREATE FUNCTION ${fn[1]}()` : flat;
}

export function verdict(result: Result, release: { oldVersion: string; newVersion: string }, mode: Options['mode']): string {
  if (result.ship) {
    return mode === 'window'
      ? `Yes. ${release.newVersion} fits in the maintenance window.`
      : `Yes. ${release.newVersion} can go out while people use ${release.oldVersion}.`;
  }
  const n = result.findings.length;
  return `No. ${n} ${n === 1 ? 'reason' : 'reasons'} to stop ${release.newVersion}.`;
}

export function wayBack(result: Result, newVersion: string): string {
  if (result.steps.some(s => s.error)) return 'unknown';
  if (result.noWayBackAt !== null && (!result.hidesNewWrites || result.noWayBackAt < (result.firstAfterStep ?? Infinity))) return `only before step ${result.noWayBackAt}`;
  return result.hidesNewWrites ? `only until ${newVersion} writes` : 'at every step';
}

/** The clean-up must not run with the first part, so it is handed over as its own file. */
export function phases(script: string): { before: string; after: string | null } {
  const at = script.search(/^[ \t]*--[ \t]*phase:[ \t]*after\b/im);
  return at < 0 ? { before: script, after: null } : { before: script.slice(0, at), after: script.slice(at) };
}

/** Tables the reader can give production row counts for. */
export function rowTables(options: Options, result: Result | null): string[] {
  const names = result ? Object.keys(result.rehearsalRows) : Object.keys(options.rows);
  return names.filter(n => !n.startsWith('__')).sort((a, b) => (options.rows[b] ?? 0) - (options.rows[a] ?? 0));
}

export const working = (results: QueryResult[]) => `${results.filter(q => q.ok).length} of ${results.length}`;
