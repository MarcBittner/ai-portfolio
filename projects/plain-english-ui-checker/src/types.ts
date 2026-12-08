export type Variant = 'original' | 'renamed' | 'restructured' | 'menu';
export const VARIANTS: Variant[] = ['original', 'renamed', 'restructured', 'menu'];

export interface El {
  ref: number;
  role: 'button' | 'link' | 'textbox';
  name: string;
  context: string;
  submit: boolean;
  testid: string | null;
  id: string | null;
  collapsed: boolean;
}

export interface Action {
  kind: 'click' | 'fill' | 'assert';
  clause: string;
  intent: string;
  context: string;
  want: 'textbox' | 'button' | 'submit';
  value: string;
  subject: string;
}

export interface Locator {
  role: string;
  name: string;
  context: string;
  css: string | null;
  submit: boolean;
}

export interface CachedStep {
  action: Action;
  locator: Locator | null;
  opener?: boolean;
}

export interface CacheEntry {
  key: string;
  goal: string;
  steps: CachedStep[];
  recordedOn: Variant;
  hits: number;
  repairs: Repair[];
  updatedAt: string;
}

export type Tier = 'locator-drift' | 'renamed' | 'replanned';

export interface Repair {
  step: number;
  tier: Tier;
  variant: Variant;
  was: string;
  now: string;
}

export interface StepRecord {
  i: number;
  clause: string;
  what: string;
  source: 'plan' | 'cache' | 'healed';
  ok: boolean;
  note: string;
  ms: number;
  shot: number | null;
}

export type PlannerKind = 'rules' | 'llm';

export interface RunOpts {
  goal: string;
  variant: Variant;
  useCache: boolean;
  heal: boolean;
  planner: PlannerKind;
  delayMs: number;
  shots: boolean;
}

export interface RunMetrics {
  perceptions: number;
  decisions: number;
  modelCalls: number;
  ms: number;
}

export interface Run extends RunOpts {
  id: string;
  status: 'queued' | 'running' | 'paused' | 'passed' | 'failed' | 'stopped';
  steps: StepRecord[];
  repairs: Repair[];
  metrics: RunMetrics;
  cacheState: 'miss' | 'hit' | 'off';
  plannerLabel: string;
  note: string;
  paused: boolean;
  stop: boolean;
  stepOnce: boolean;
  shotData: Buffer[];
}
