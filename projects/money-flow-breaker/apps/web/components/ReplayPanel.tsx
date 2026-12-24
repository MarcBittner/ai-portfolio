'use client';
import { formatCents } from 'money-flow-breaker/compare';
import type { Row } from 'money-flow-breaker/compare';
import type { View } from 'money-flow-breaker';
import { LOOK } from '../lib/look';
import { Ledger } from './Ledger';
import { caseTitle } from '../lib/api';
import type { Cell, Replay, State } from '../lib/api';

const NAMES: Record<string, string> = { charge: 'Gift charged', buy: 'Portfolio bought', account: 'Student account', move: 'Moved to student account', payout: 'Paid out to bank' };
const nameOf = (reference: string) => {
  const [gift, kind = ''] = reference.split('/');
  const [base, n] = kind.split('-');
  return `${NAMES[base!] ?? reference}${n ? `, request ${n}` : ''}${gift === 'gift-1' ? '' : ` (${gift})`}`;
};

function List({ rows, before }: { rows: Row[]; before: Row[] }) {
  if (!rows.length) return <p className="text-sm text-stone-500">Nothing yet.</p>;
  const count = (list: Row[], r: Row) => list.filter((x) => x.reference === r.reference && x.status === r.status).length;
  const doubled = [...new Set(rows.map((r) => r.reference))].filter((ref) => rows.filter((r) => r.reference === ref).length > 1);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={`border-b border-stone-100 ${count(rows, r) > count(before, r) ? 'bg-yellow-100' : ''}`}>
              <td className="py-1.5 pr-2">{nameOf(r.reference)}</td>
              <td className="py-1.5 pr-2 text-right tabular-nums">{r.cents ? formatCents(r.cents) : ''}</td>
              <td className="py-1.5 text-stone-600">{r.status}</td>
            </tr>
          ))}
          {doubled.map((ref) => {
            const same = rows.filter((r) => r.reference === ref);
            const sum = same.reduce((n, r) => n + r.cents, 0);
            return (
              <tr key={ref} className="font-semibold text-red-800">
                <td className="py-1.5 pr-2">{nameOf(ref)}, together</td>
                <td className="py-1.5 pr-2 text-right tabular-nums">{sum ? formatCents(sum) : `${same.length} times`}</td>
                <td>twice</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

interface Props {
  state: State;
  replay: Replay | null;
  cell: Cell | null;
  step: number;
  busy: boolean;
  error: string | null;
  isSafe: boolean;
  isFirst: boolean;
  onStep: (n: number) => void;
  onCase: (id: string) => void;
  onVersion: (safe: boolean) => void;
  onAnswer: (key: string, action: string) => void;
}

export function ReplayPanel({ state, replay, cell, step, busy, error, isSafe, isFirst, onStep, onCase, onVersion, onAnswer }: Props) {
  if (!replay) {
    return (
      <p className="text-sm text-stone-600" role="status">
        {error ?? (busy ? 'Playing the case…' : 'Press a cell of the map to see that break step by step.')}
      </p>
    );
  }
  const last = replay.frames.length - 1;
  const frame = replay.frames[step]!;
  const viewAt = (i: number): View | null => replay.frames.slice(0, i + 1).findLast((f) => f.view)?.view ?? null;
  const view = viewAt(step);
  const before = viewAt(step - 1);
  const atEnd = step === last;
  return (
    <div className="space-y-4" aria-busy={busy}>
      <div className="flex flex-wrap items-center gap-2">
        {cell && cell.cases.length > 1 ? (
          <select aria-label="Place of the break" className="rounded border border-stone-300 px-2 py-1.5 text-sm" value={replay.caseId} onChange={(e) => onCase(e.target.value)}>
            {cell.cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.verdict}: {caseTitle(state, c.id)}
              </option>
            ))}
          </select>
        ) : (
          <strong className="text-sm">{caseTitle(state, replay.caseId)}</strong>
        )}
        <span className="flex overflow-hidden rounded-lg border border-stone-300 text-sm">
          <button className={`px-3 py-1.5 ${isFirst ? 'bg-stone-900 text-white' : ''}`} aria-pressed={isFirst} disabled={busy} onClick={() => onVersion(false)}>
            First version
          </button>
          <button className={`px-3 py-1.5 ${isSafe ? 'bg-stone-900 text-white' : ''}`} aria-pressed={isSafe} disabled={busy} onClick={() => onVersion(true)}>
            Safe version
          </button>
        </span>
      </div>
      {error && <p role="alert" className="text-sm text-red-800">{error}</p>}

      <div className={`rounded-lg border p-3 ${frame.broke ? 'border-red-300 bg-red-50' : 'border-stone-200 bg-stone-50'}`} aria-live="polite">
        <p className="text-xs text-stone-600">
          Step {step + 1} of {last + 1}, {frame.at.slice(0, 19).replace('T', ' ')} UTC (invented clock){frame.broke ? ', the break' : ''}
        </p>
        <p className="mt-1 min-h-6 font-semibold">{frame.text}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <button className="secondary" disabled={step === 0} onClick={() => onStep(step - 1)}>Back</button>
        <button className="primary" disabled={atEnd} onClick={() => onStep(step + 1)}>Next</button>
        <button className="secondary" disabled={atEnd} onClick={() => onStep(last)}>Go to the end</button>
      </div>

      <div className="grid gap-3 lg:grid-cols-3">
        <section className="min-w-0 rounded-lg border border-stone-200 p-3">
          <h3 className="mb-2 text-sm font-semibold">The student&apos;s phone</h3>
          <p className={`rounded-xl bg-stone-900 p-4 text-white ${view?.told.text !== before?.told.text ? 'ring-4 ring-yellow-300' : ''}`}>{view?.told.text ?? 'No gift yet.'}</p>
        </section>
        <section className="min-w-0 rounded-lg border border-stone-200 p-3">
          <h3 className="mb-2 text-sm font-semibold">Our records</h3>
          <List rows={view?.ours ?? []} before={before?.ours ?? []} />
        </section>
        <section className="min-w-0 rounded-lg border border-stone-200 p-3">
          <h3 className="mb-2 text-sm font-semibold">The payment company&apos;s and the brokerage&apos;s own lists</h3>
          <List rows={view?.theirs ?? []} before={before?.theirs ?? []} />
        </section>
      </div>

      {atEnd && (
        <div className="space-y-3">
          <p>
            Result: <span className={`rounded border px-2 py-0.5 text-sm font-semibold ${LOOK[replay.verdict]}`}>{replay.verdict}</span>
          </p>
          {replay.problems.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm">{replay.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
          {view?.questions.map((q) => (
            <div key={q.key} className="rounded-lg border border-sky-300 bg-sky-50 p-3 text-sm">
              <p className="font-semibold">For {q.who}: {q.title}</p>
              <ul className="my-2 list-disc pl-5">{q.facts.map((f) => <li key={f}>{f}</li>)}</ul>
              <div className="flex flex-wrap gap-2">
                {q.actions.map((a) => (
                  <button key={a.id} className="secondary" disabled={busy} onClick={() => onAnswer(q.key, a.id)}>{a.label}</button>
                ))}
              </div>
            </div>
          ))}
          <Ledger runId={replay.runId} />
        </div>
      )}
    </div>
  );
}
