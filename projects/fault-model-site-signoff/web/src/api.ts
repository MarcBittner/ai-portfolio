export type Verdict = 'go_live' | 'beside' | 'hold';
export type Split = 'wafers' | 'lots';
export type Build = 'rc1' | 'rc2' | 'rc3';

export interface Setting { level: number; false_stop_cost: number; missed_wafer_cost: number }
export interface Rules {
  max_disagree_pct: number; min_fault_lots: number; min_good_per_chamber: number; max_false_per_100: number;
}
export interface Check { key: string; title: string; state: 'pass' | 'fail' | 'open'; text: string; step: string; who: string }
export interface Tally { false: number; missed: number; caught: number; cost_week: number }
export interface CurvePoint extends Tally { level: number }
export interface OddRun { run: string; chamber: string; notebook: number; product: number | null }
export interface Chamber { name: string; good: number; false: number; per_100: number | null; thin: boolean; too_noisy: boolean }
export interface Site {
  site: string; verdict: Verdict; blocked_by: string | null; reason: string; who: string; step: string; checks: Check[];
  wafers: number; disagree: number; disagree_pct: number; clean_wafers: number; clean_lots: number; faulty: number;
  fault_lots: number; weeks: number | null; weeks_to_evidence: number | null; chambers: Chamber[];
  model: Tally | null; limits: Tally | null; saving_week: number | null; setting: Setting;
  disagree_runs: OddRun[]; curve: CurvePoint[];
  after_fix?: { verdict: Verdict; reason: string; saving_week: number | null; who: string; step: string };
  about: { makes: string; link: string; in_notebook: boolean } | null;
}
export interface Work {
  site: string; who: string; step: string; blocked_by: string; saving_week: number | null; then: Verdict | null;
}
export interface TestResult { faulty: number; caught: number; pct: number }
export interface Result {
  sites: Site[]; work: Work[]; unseen: { faulty: number; caught: number; pct: number | null }; release_level: number;
  sample: { split: Split; build: Build; test: TestResult; claim: TestResult } | null;
}
export interface Question {
  csv?: string; split: Split; build: Build; release_level?: number; settings: Record<string, Setting>; rules: Rules;
}
export interface Scores {
  notebook_score: number; product_score: number;
  features: { sensor: string; unit: string; names: string[]; notebook: number[]; product: number[] }[];
}
export interface Wafer extends Scores { run: string; chamber: string; site: string; fault: boolean; values: (number | null)[][] }
export interface Note { site: string; orders: string[]; explanation: string; written_by: 'rules' | 'model'; why_rules: string }

async function call<T>(path: string, body?: unknown): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? {} : {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error('The server did not answer. Check your connection and try again.');
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : 'The server could not answer. Try again in a moment.');
  }
  return data as T;
}

export const judge = (q: Question) => call<Result>('/api/judge', q);
export const fieldNote = (q: Question, site: string) => call<Note>('/api/note', { ...q, site });
export const wafer = (run: string, split: Split, build: Build) =>
  call<Wafer>(`/api/wafer/${encodeURIComponent(run)}?split=${split}&build=${build}`);
export const scoreTrace = (chamber: string, split: Split, build: Build, values: (number | null)[][]) =>
  call<Scores>('/api/trace', { chamber, split, build, values });
