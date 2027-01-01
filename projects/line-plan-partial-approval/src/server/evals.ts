// Scores the recorded runs: each from the plan it ends with when every proposal gets a yes.
import { loadTurns, replay, type Run } from '../agent/recorded';
import { samplePlan } from '../core/data';
import { applyChanges, show } from '../core/rules';
import { judge, TASKS, type Task } from '../core/tasks';
import type { Evals, Side, SetName, SetSummary } from '../core/view';

// US dollars per million tokens for the model the answers were recorded with.
export const PRICE = {
  input: 2,
  output: 10,
  source: 'https://platform.claude.com/docs/en/about-claude/pricing',
  read: 'January 1, 2027',
};

export const cost = (run: Run) => (run.inputTokens * PRICE.input + run.outputTokens * PRICE.output) / 1e6;

/** Two-sided sign test on the requests that changed between right and wrong. */
export function signTest(mended: number, broke: number): number {
  const n = mended + broke;
  if (!n) return 1;
  let term = 0.5 ** n;
  let tail = 0;
  for (let k = 0; k <= Math.min(mended, broke); k++) {
    tail += term;
    term *= (n - k) / (k + 1);
  }
  return Math.min(1, 2 * tail);
}

export const verdict = (mended: number, broke: number) =>
  signTest(mended, broke) >= 0.05 ? 'too close to tell' : mended > broke ? 'better with the sentence' : 'worse with the sentence';

function side(task: Task, run: Run): Side {
  const base = samplePlan();
  const end = applyChanges(base, run.changes);
  const failures = judge(task, end);
  return {
    right: !failures.length,
    failures,
    toolCalls: run.toolCalls,
    cost: cost(run),
    say: run.say,
    proposals: run.changes.map(
      (c) => `Item ${c.item} (${base[c.item - 1]!.name}): ${show(c.field, base[c.item - 1]![c.field])} to ${show(c.field, c.to)}`,
    ),
    steps: run.steps.map((calls) =>
      calls.map((c) => ({
        call: `${c.tool}(${Object.keys(c.args).length && c.tool !== 'propose_changes' ? Object.values(c.args).join(', ') : ''})`,
        result: brief(c.tool, c.result),
      })),
    ),
  };
}

function brief(tool: string, result: unknown): string {
  const r = result as Record<string, unknown>;
  if (Array.isArray(result)) return `${result.length} ${tool === 'list_fabrics' ? 'cloths' : 'items'}`;
  if (r.error) return String(r.error);
  if (tool === 'propose_changes')
    return r.accepted ? `accepted ${r.accepted} changes` : `refused: ${(r.refused as string[]).join(' ')}`;
  if (tool === 'items_of_fabric') return `${(r.items as unknown[]).length} items, ${Number(r.total_yards).toLocaleString('en-US')} yards`;
  if (tool === 'season_figures') return `markup ${r.markup_percent}%`;
  return `${r.name}, $${r.price}, ${r.fabric}`;
}

function summary(set: SetName, rows: Evals['rows']): SetSummary {
  const mine = rows.filter((r) => r.set === set);
  const total = (k: 'without' | 'with') => ({
    right: mine.filter((r) => r[k].right).length,
    toolCalls: mine.reduce((n, r) => n + r[k].toolCalls, 0),
    cost: mine.reduce((n, r) => n + r[k].cost, 0),
  });
  const mended = mine.filter((r) => !r.without.right && r.with.right).map((r) => r.id);
  const broke = mine.filter((r) => r.without.right && !r.with.right).map((r) => r.id);
  return { set, count: mine.length, without: total('without'), with: total('with'), mended, broke, verdict: verdict(mended.length, broke.length) };
}

export async function runEvals(dir: string): Promise<Evals> {
  const rows: Evals['rows'] = [];
  for (const task of TASKS) {
    const one = async (w: boolean) => side(task, await replay(loadTurns(dir, task, w), task, w));
    rows.push({ id: task.id, set: task.set, ask: task.ask, without: await one(false), with: await one(true) });
  }
  return { price: PRICE, rows, sets: [summary('build', rows), summary('aside', rows)] };
}
