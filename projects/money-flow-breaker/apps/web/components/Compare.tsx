'use client';
import { compare, CsvError, FIELDS, findingsToCsv, formatCents, guessColumns, OUTCOMES, parseCsv, readRows } from 'money-flow-breaker/compare';
import type { Columns, Comparison } from 'money-flow-breaker/compare';
import { useMemo, useState } from 'react';

const OURS = `reference,date,amount,status
gift-101,2027-03-01,"1,000.00",posted
gift-102,2027-03-01,"1,000.00",posted
gift-103,2027-03-02,"1,000.00",posted
gift-104,2027-03-02,"1,000.00",posted
gift-105,2027-03-03,"1,000.00",posted
gift-107,2027-03-04,"1,000.00",paid
`;
const THEIRS = `client_reference,created,total,state
gift-101,2027-03-01,1000.00,executed
gift-102,2027-03-01,1000.00,executed
gift-102,2027-03-01,1000.00,executed
gift-103,2027-03-02,100.00,executed
gift-105,2027-03-03,1000.00,executed
gift-106,2027-03-03,1000.00,executed
gift-107,2027-03-04,1000.00,returned
`;

function useSide(sample: string) {
  const [text, setText] = useState(sample);
  const [chosen, setChosen] = useState<Partial<Columns>>({});
  const header = useMemo(() => {
    try {
      return parseCsv(text).header;
    } catch {
      return [];
    }
  }, [text]);
  const guess = guessColumns(header);
  const columns = Object.fromEntries(FIELDS.map((f) => [f, chosen[f] && header.includes(chosen[f]) ? chosen[f] : guess[f]])) as Columns;
  return { text, setText, header, columns, choose: (f: keyof Columns, v: string) => setChosen((c) => ({ ...c, [f]: v })) };
}

function Side({ title, side }: { title: string; side: ReturnType<typeof useSide> }) {
  return (
    <div className="min-w-0 space-y-2">
      <label className="block text-sm font-semibold">
        {title}
        <textarea
          className="mt-1 block h-44 w-full rounded-lg border border-stone-300 p-2 font-mono text-xs font-normal"
          spellCheck={false}
          value={side.text}
          onChange={(e) => side.setText(e.target.value)}
        />
      </label>
      <div className="flex flex-wrap gap-2">
        {FIELDS.map((f) => (
          <label key={f} className="text-xs text-stone-600">
            Column for {f}
            <select className="block rounded border border-stone-300 bg-white px-1.5 py-1 text-stone-900" value={side.columns[f]} onChange={(e) => side.choose(f, e.target.value)}>
              {!side.columns[f] && <option value="">choose</option>}
              {side.header.map((h, i) => <option key={i} value={h}>{h}</option>)}
            </select>
          </label>
        ))}
      </div>
    </div>
  );
}

export function Compare() {
  const ours = useSide(OURS);
  const theirs = useSide(THEIRS);
  const [result, setResult] = useState<Comparison | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = () => {
    setResult(null);
    setError(null);
    let side = 'Our records';
    try {
      const here = readRows(ours.text, ours.columns);
      side = 'Their list';
      setResult(compare(here, readRows(theirs.text, theirs.columns)));
    } catch (e) {
      if (!(e instanceof CsvError)) throw e;
      setError(`${side}: ${e.message}`);
    }
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([findingsToCsv(result!.findings)], { type: 'text/csv' }));
    Object.assign(document.createElement('a'), { href: url, download: 'comparison.csv' }).click();
    URL.revokeObjectURL(url);
  };
  const shown = result?.findings.filter((f) => f.outcome !== 'matched') ?? [];
  return (
    <div className="space-y-4">
      <p className="text-sm text-stone-600">
        Paste two lists with a header line, at most 5 MB each: CSV, or cells copied from a spreadsheet. They stay in the memory of this browser tab: nothing is sent and nothing is stored. The breaker compares with the same function after every run.
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        <Side title="Our records" side={ours} />
        <Side title="The payment company's or brokerage's list" side={theirs} />
      </div>
      <div className="flex flex-wrap gap-2">
        <button className="primary" onClick={run}>Compare</button>
        {result && <button className="secondary" onClick={download}>Download result as CSV</button>}
      </div>
      {error && <p role="alert" className="text-sm font-semibold text-red-800">{error}</p>}
      {result && (
        <div className="space-y-3" role="status">
          <ul className="flex flex-wrap gap-2 text-sm">
            {OUTCOMES.map((o) => (
              <li key={o} className={`rounded-lg border px-3 py-1.5 ${o !== 'matched' && result.counts[o] ? 'border-red-300 bg-red-50' : 'border-stone-200'}`}>
                <strong className="tabular-nums">{result.counts[o]}</strong> {o}
              </li>
            ))}
          </ul>
          {shown.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-left text-sm">
                <thead className="text-xs text-stone-600">
                  <tr>{['Result', 'Reference', 'Our line', 'Their line'].map((h) => <th key={h} className="border-b border-stone-200 py-1.5 pr-3 font-medium">{h}</th>)}</tr>
                </thead>
                <tbody>
                  {shown.slice(0, 200).map((f, i) => (
                    <tr key={i} className="border-b border-stone-100">
                      <td className="py-1.5 pr-3 font-semibold">{f.outcome}</td>
                      <td className="py-1.5 pr-3">{f.reference}</td>
                      {[f.here, f.there].map((rows, j) => (
                        <td key={j} className="py-1.5 pr-3 tabular-nums">{rows.map((r) => `${r.date}, ${formatCents(r.cents)}, ${r.status}`).join('; ') || (f.outcome === 'twice' ? 'no second line' : 'none')}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              {shown.length > 200 && <p className="mt-2 text-sm">The first 200 of {shown.length} are shown. The download has all.</p>}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
