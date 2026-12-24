import { type ChangeEvent, useEffect, useState } from 'react';
import type { Bench, Tables } from '../app/useBench';
import { LIMITS } from '../bench/tables';

const FIELDS: [keyof Tables, string][] = [['contracts', 'Contract prices'], ['products', 'Products']];

export function Prices({ bench }: { bench: Bench }) {
  const [draft, setDraft] = useState(bench.tables);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => { setDraft(bench.tables); setProblem(null); }, [bench.tables]);

  const load = (key: keyof Tables) => async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 50_000) { setProblem('The file is larger than 50 KB.'); return; }
    const text = await file.text();
    setDraft((d) => ({ ...d, [key]: text }));
  };
  const use = () => {
    try { bench.useTables(draft); setProblem(null); } catch (e) { setProblem(e instanceof Error ? e.message : String(e)); }
  };
  return (
    <section>
      <h2>The prices to test with</h2>
      <p>The checks are built from these tables: every first and last day, every quantity break, and buyers who follow each other on the same product. Paste your own as CSV, up to {LIMITS.contracts} contract lines and {LIMITS.products} products.</p>
      <div className="tables">
        {FIELDS.map(([key, name]) => (
          <div key={key}>
            <label htmlFor={key}>{name}</label>
            <textarea id={key} className="code short" spellCheck={false} wrap="off" value={draft[key]} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
            <label className="upload">Load a CSV file <input type="file" accept=".csv,text/csv,text/plain" onChange={load(key)} /></label>
          </div>
        ))}
      </div>
      {problem && <p className="error" role="alert">{problem}</p>}
      <div className="row"><button type="button" className="main" disabled={bench.busy !== null} onClick={use}>Use these prices</button></div>
    </section>
  );
}
