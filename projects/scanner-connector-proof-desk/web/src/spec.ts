export const FIELDS = ['title', 'rule', 'asset', 'severity', 'path', 'line', 'detail'] as const;
export const SEVERITIES = ['critical', 'high', 'medium', 'low', 'info'] as const;
export type Missing = 'close' | 'close_if_scanned' | 'keep';

export interface Spec {
  findings_at: string;
  fields: Record<string, string | null>;
  severity_map: Record<string, string>;
  key: string[];
  coverage: { at: string; name: string; status: string | null; done: string[] } | null;
  missing: Missing;
  mask_secrets: boolean;
  scanned_at: string | null;
}

export interface Check {
  id: 'stable' | 'unique' | 'closing' | 'severity' | 'secrets' | 'lands';
  title: string;
  ok: boolean;
  bad: number;
  says: string;
  examples: string[];
  values?: { value: string; count: number; to: string | null }[];
}

export interface Proof {
  ok: boolean;
  failed: number;
  checks: Check[];
  replay: { first_open: number; rows: [number, number]; open: number; duplicates: number; close: number; wrong: number; left_open: number; held: number; again: number };
  still_there: number;
  not_judged: number;
  scanned_at: [string, string];
  fields: string[];
  steady: string[];
  covered: string[] | null;
}

export interface Proposal {
  spec: Spec;
  by: 'rules' | 'model';
  note: string;
  refused: string[];
  reason: string;
  model_key: string[] | null;
  outline: { rows: number; fields: { field: string; different_values: number; example_shape: string }[]; severity_values: string[] };
}

export interface KeyOption { key: string[]; lost: number; moved: number }

const s = (n: number, one: string, more = `${one}s`) => `${n} ${n === 1 ? one : more}`;

/** The verdict in the customer's terms: what the second run would do to their tickets. */
export function verdict(p: Proof): string {
  if (p.ok) return 'Between these two runs it opens and closes only what the scans show to have changed.';
  const harm = [
    p.replay.duplicates && `open ${s(p.replay.duplicates, 'duplicate ticket')}`,
    p.replay.wrong && `close ${s(p.replay.wrong, 'ticket')} nobody has shown to be fixed`,
    p.replay.held && `hold back ${s(p.replay.held, 'finding')}`,
  ].filter(Boolean) as string[];
  if (!harm.length) return 'The replay itself is clean, but a check below fails.';
  const last = harm.pop();
  return `On the second run it would ${harm.length ? `${harm.join(', ')} and ` : ''}${last}.`;
}

export const toggleKey = (spec: Spec, field: string): Spec => ({
  ...spec, key: spec.key.includes(field) ? spec.key.filter((k) => k !== field) : [...spec.key, field],
});

export function setLevel(spec: Spec, value: string, level: string): Spec {
  const severity_map = { ...spec.severity_map };
  if (level) severity_map[value] = level;
  else delete severity_map[value];
  return { ...spec, severity_map };
}

/** The steady fields plus whatever the key holds now, so that a bad choice can be seen and taken out. */
export const keyChoices = (p: Proof, spec: Spec) => [...new Set([...p.steady, ...spec.key])].sort();

export const sameKey = (a: string[], b: string[]) => a.length === b.length && a.every((k) => b.includes(k));
