import type { Build, Result, Site, Split, Verdict } from './api';

export interface Place { site: string | null; split: Split; build: Build }
/** `level` sets the alarm level of the open site; the rest changes the address. */
export type Action = Partial<Place> & { level?: number };
export interface Guide { text: string; label: string; action: Action | null }

export const SPLITS: Record<Split, string> = { wafers: 'Wafers picked at random', lots: 'Whole lots kept apart' };
export const BUILDS: Record<Build, string> = {
  rc1: 'Counts a missing sample as zero', rc2: 'Repeats the last value', rc3: 'Skips a missing sample',
};
export const VERDICTS: Record<Verdict, { mark: string; name: string; means: string }> = {
  go_live: { mark: '✓', name: 'Go live', means: 'The model may stop tools.' },
  beside: { mark: '‖', name: 'Run beside', means: "It logs. Today's limits stop the tools." },
  hold: { mark: '✕', name: 'Hold', means: 'Do not install it.' },
};

export function toHash(p: Place): string {
  const parts = [`split=${p.split}`, `build=${p.build}`];
  if (p.site) parts.push(`site=${encodeURIComponent(p.site)}`);
  return '#' + parts.join('&');
}

export function fromHash(hash: string): Place {
  const got = new URLSearchParams(hash.replace(/^#/, ''));
  const split = got.get('split'), build = got.get('build');
  return {
    site: got.get('site') || null,
    split: split === 'lots' ? 'lots' : 'wafers',
    build: build === 'rc2' || build === 'rc3' ? build : 'rc1',
  };
}

export function headline(sites: { verdict: Verdict }[]): string {
  const live = sites.filter(s => s.verdict === 'go_live').length;
  if (sites.length === 1) return live ? 'The site may go live.' : 'The site may not go live yet.';
  if (!live) return 'No site may go live yet.';
  return live === sites.length ? `All ${live} sites may go live.` : `${live} of ${sites.length} sites may go live.`;
}

/** The next useful press on the sample, or null when there is none. */
export function guide(r: Result, open: string | null = null): Guide | null {
  if (!r.sample) return null;
  if (r.sample.split === 'wafers') {
    return {
      text: 'Keep whole lots out of the training, test on those, and each site gets an honest answer.',
      label: 'Retrain, whole lots apart', action: { split: 'lots' },
    };
  }
  const differs = r.sites.find(s => s.blocked_by === 'same_answer');
  if (differs) {
    if (open !== differs.site) {
      return { text: `At ${differs.site} the product gives other alarms than the notebook.`, label: `Open ${differs.site}`,
        action: { site: differs.site } };
    }
    return r.sample.build === 'rc1'
      ? { text: 'This build counts a missing sample as zero. The team has a fix that repeats the last value.',
        label: 'Load build rc2', action: { build: 'rc2' } }
      : { text: `Still wrong on ${differs.disagree_pct.toFixed(1)}% of the wafers. The next build skips missing samples, as the notebook does.`,
        label: 'Load build rc3', action: { build: 'rc3' } };
  }
  const misses = r.sites.find(s => s.blocked_by === 'misses' || s.blocked_by === 'cost');
  if (misses) {
    if (open !== misses.site) {
      const fault = misses.blocked_by === 'misses' ? 'lets more faulty wafers through' : 'costs more';
      return { text: `At ${misses.site} the model ${fault} than today's limits.`, label: `Open ${misses.site}`,
        action: { site: misses.site } };
    }
    const better = bestLevel(misses);
    return better === null
      ? { text: "No alarm level beats today's limits here. The model needs more training.", label: '', action: null }
      : { text: `At level ${better.toFixed(2)} the model lets no more faulty wafers through than today's limits, and it costs less.`,
        label: `Set alarm level ${better.toFixed(2)}`, action: { level: better } };
  }
  const moved = r.sites.find(s => s.blocked_by === 'level');
  return moved ? { text: `${moved.site} runs beside today's limits: the wafers that helped to pick the new level cannot also prove it. `
    + 'New fault lots have to.', label: '', action: null } : null;
}

/** The cheapest level that beats today's limits on cost and lets no more faulty wafers through. */
function bestLevel(s: Site): number | null {
  const limits = s.limits;
  if (!limits) return null;
  const fit = s.curve.filter(p => p.missed <= limits.missed && p.cost_week < limits.cost_week);
  return fit.length ? fit.reduce((a, b) => (b.cost_week < a.cost_week ? b : a)).level : null;
}

export function money(value: number | null): string {
  if (value === null) return 'not known';
  return (value < 0 ? '−$' : '$') + Math.abs(Math.round(value)).toLocaleString('en-US');
}

/** The samples of one sensor, or a sentence that says what is wrong. An empty place is a missing sample. */
export function parseTrace(text: string, places: number): (number | null)[] | string {
  const cells = text.trim().split(/[,;\t]/).map(c => c.trim());
  const bad = cells.find(c => c !== '' && !Number.isFinite(Number(c)));
  if (bad !== undefined) return `"${bad.slice(0, 20)}" is not a number.`;
  const wide = cells.find(c => Math.abs(Number(c)) > 100_000);
  if (wide !== undefined) return `"${wide.slice(0, 20)}" is out of range. Use a number from -100,000 to 100,000.`;
  if (cells.length !== places) {
    return `${cells.length} places found, ${places} needed. Leave a place empty for a missing sample.`;
  }
  return cells.map(c => (c === '' ? null : Number(c)));
}
