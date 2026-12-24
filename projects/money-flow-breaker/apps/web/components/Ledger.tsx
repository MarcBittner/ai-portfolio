'use client';
import { formatCents } from 'money-flow-breaker/compare';
import { useEffect, useState } from 'react';
import { call } from '../lib/api';
import type { Entry } from '../lib/api';

/** Every entry of one run, read from the database after the run. */
export function Ledger({ runId }: { runId: string }) {
  const [entries, setEntries] = useState<Entry[] | null>(null);
  useEffect(() => {
    let current = true;
    void call<{ entries: Entry[] }>('GET', `runs/${runId}`).then((r) => current && setEntries(r.entries), () => current && setEntries([]));
    return () => {
      current = false;
    };
  }, [runId]);
  if (!entries?.length) return null;
  const movements = [...new Set(entries.map((e) => e.movement))].map((id) => entries.filter((e) => e.movement === id));
  return (
    <div>
      <h3 className="text-sm font-semibold">Our records in full. Entries are only added, never changed.</h3>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] text-left text-sm">
          <thead className="text-xs text-stone-600">
            <tr>{['No.', 'Entry', 'From', 'To', 'Amount'].map((h) => <th key={h} className="border-b border-stone-200 py-1.5 pr-3 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody>
            {movements.map((lines, i) => {
              const from = lines.find((l) => l.cents < 0);
              const to = lines.find((l) => l.cents > 0);
              const old = movements.findIndex((m) => m[0]!.movement === lines[0]!.reverses);
              return (
                <tr key={lines[0]!.movement} className="border-b border-stone-100">
                  <td className="py-1.5 pr-3 tabular-nums">{i + 1}</td>
                  <td className="py-1.5 pr-3">{lines[0]!.memo}{old >= 0 && ` (reverses no. ${old + 1})`}</td>
                  <td className="py-1.5 pr-3">{from?.account}</td>
                  <td className="py-1.5 pr-3">{to?.account}</td>
                  <td className="py-1.5 pr-3 tabular-nums">{to && formatCents(to.cents)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-1 text-sm">All lines together: {formatCents(entries.reduce((n, e) => n + e.cents, 0))}</p>
    </div>
  );
}
