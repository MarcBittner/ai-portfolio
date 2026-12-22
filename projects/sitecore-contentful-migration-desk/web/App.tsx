import { useEffect, useState } from 'react';
import { ContentfulPage } from '../src/render/contentful';
import { SitecorePage } from '../src/render/source';
import { contentfulId } from '../src/shared/route';
import {
  emptyDecisions,
  type Decisions,
  type Locale,
  type Problem,
  type RunResult,
  type TargetType,
} from '../src/shared/types';

const TABS = ['Dry run', 'Field mapping', 'Compare pages', 'Import'] as const;
type Tab = (typeof TABS)[number];
type Decide = (change: (d: Decisions) => void) => void;

const TYPE_NAMES: Record<TargetType, string> = {
  Symbol: 'Short text',
  RichText: 'Rich text',
  Asset: 'Media (asset)',
  Link: 'Link object',
  EntryLinks: 'References',
  Date: 'Date',
  Omit: 'Leave out',
};

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, { method: 'POST', body: JSON.stringify(body) });
  const json = await res.json();
  if (!res.ok) throw new Error(json.error ?? res.statusText);
  return json as T;
}

export function App() {
  const [tab, setTab] = useState<Tab>('Dry run');
  const [decisions, setDecisions] = useState(emptyDecisions);
  const [result, setResult] = useState<RunResult>();
  const [environment, setEnvironment] = useState<Record<string, string>>({});
  const [log, setLog] = useState<string[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    let current = true;
    post<RunResult>('/api/dry-run', { decisions })
      .then((r) => current && (setResult(r), setError('')))
      .catch((e: Error) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [decisions]);

  const decide: Decide = (change) => {
    const next = structuredClone(decisions);
    change(next);
    setDecisions(next);
  };

  const reset = () => {
    setDecisions(emptyDecisions());
    setEnvironment({});
    setLog([]);
  };

  if (!result) return <main>{error || 'Reading the Sitecore export…'}</main>;
  const passing = result.checks.filter((c) => c.passed).length;
  const matching = result.pages.filter((p) => !p.differences.length).length;
  const ready = passing === result.checks.length;

  return (
    <main>
      <header className="top">
        <div>
          <h1>Sitecore to Contentful migration desk</h1>
          <p>
            Turn a Sitecore export into Contentful content models and entries, and prove the React pages still show the
            same thing before anything is imported.
          </p>
        </div>
        <button onClick={reset}>Reset</button>
      </header>
      <div className="stats">
        <span className={ready ? 'ok' : 'bad'}>
          {passing} of {result.checks.length} checks pass
        </span>
        <span className={matching === result.pages.length ? 'ok' : 'bad'}>
          {matching} of {result.pages.length} pages match
        </span>
        <span>
          {result.entries.length} entries · {result.contentTypes.length} content types · {result.assets.length} assets
        </span>
      </div>
      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t} className={t === tab ? 'on' : ''} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </nav>
      {error && <p className="bad">{error}</p>}
      {tab === 'Dry run' && <Checks result={result} decisions={decisions} decide={decide} />}
      {tab === 'Field mapping' && <Mapping result={result} decide={decide} />}
      {tab === 'Compare pages' && <Compare result={result} />}
      {tab === 'Import' && (
        <section>
          <p>
            No Contentful space is connected. Import writes into an environment held in this browser tab, with the same
            ids every run, so a second run changes nothing.
          </p>
          <div className="row">
            <button
              className="primary"
              disabled={!ready}
              onClick={() =>
                post<{ created: number; updated: number; unchanged: number; environment: Record<string, string> }>(
                  '/api/import',
                  { decisions, environment },
                )
                  .then((r) => {
                    setEnvironment(r.environment);
                    setLog((l) => [
                      ...l,
                      `Run ${l.length + 1}: ${r.created} created, ${r.updated} updated, ${r.unchanged} unchanged`,
                    ]);
                  })
                  .catch((e: Error) => setError(e.message))
              }
            >
              Import into environment
            </button>
            <button
              disabled={!ready}
              onClick={() =>
                post('/api/export', { decisions })
                  .then((file) => {
                    const url = URL.createObjectURL(
                      new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' }),
                    );
                    Object.assign(document.createElement('a'), { href: url, download: 'contentful-import.json' }).click();
                    URL.revokeObjectURL(url);
                  })
                  .catch((e: Error) => setError(e.message))
              }
            >
              Download import file
            </button>
          </div>
          {!ready && <p className="bad">Import is blocked until every check passes.</p>}
          <ul>
            {log.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}

function Checks({ result, decisions, decide }: { result: RunResult; decisions: Decisions; decide: Decide }) {
  const approved = [
    ...Object.keys(decisions.redirects).map((k) => `Redirected a broken link: ${k.split('>')[0]}`),
    ...Object.keys(decisions.alt).map(() => 'Added alt text'),
    ...Object.keys(decisions.fallback).map(() => 'Approved an en-US fallback for a missing fr-FR version'),
  ];
  return (
    <section>
      {result.checks.map((c) => (
        <article key={c.id} className={`check ${c.passed ? 'pass' : 'fail'}`}>
          <h2>
            <span>{c.passed ? 'PASS' : 'FAIL'}</span> {c.title}
          </h2>
          <p className="given">{c.given}</p>
          {c.problems.map((p) => (
            <div key={p.message} className="problem">
              <p>{p.message}</p>
              <Fix problem={p} result={result} decide={decide} />
            </div>
          ))}
        </article>
      ))}
      {approved.length > 0 && (
        <details>
          <summary>{approved.length} decisions made by a person</summary>
          <ul>
            {approved.map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        </details>
      )}
      {result.notes.map((n) => (
        <p key={n} className="note">
          Note: {n}
        </p>
      ))}
    </section>
  );
}

function TypeSelect({ rowKey, result, decide }: { rowKey: string; result: RunResult; decide: Decide }) {
  const row = result.mapping.find((r) => r.key === rowKey)!;
  return (
    <select
      aria-label={`Contentful type for ${rowKey}`}
      value={row.target ?? ''}
      onChange={(e) => decide((d) => void (d.types[rowKey] = e.target.value as TargetType))}
    >
      {!row.target && <option value="">Choose a type</option>}
      {row.options.map((o) => (
        <option key={o} value={o}>
          {TYPE_NAMES[o]}
        </option>
      ))}
    </select>
  );
}

function Fix({ problem, result, decide }: { problem: Problem; result: RunResult; decide: Decide }) {
  const [text, setText] = useState('');
  const fix = problem.fix;
  if (!fix) return null;
  if (fix.kind === 'type') return <TypeSelect rowKey={fix.key} result={result} decide={decide} />;
  if (fix.kind === 'fallback') {
    return <button onClick={() => decide((d) => void (d.fallback[fix.key] = true))}>Use en-US as fallback</button>;
  }
  if (fix.kind === 'redirect') {
    return (
      <select
        aria-label="Point the link at"
        value=""
        onChange={(e) => decide((d) => void (d.redirects[fix.key] = e.target.value))}
      >
        <option value="">Point the link at…</option>
        {fix.options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
    );
  }
  return (
    <form
      className="row"
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim()) decide((d) => void (d.alt[fix.key] = text.trim()));
      }}
    >
      <input aria-label="Alt text" placeholder="Describe the picture" value={text} onChange={(e) => setText(e.target.value)} />
      <button type="submit">Save alt text</button>
    </form>
  );
}

function Mapping({ result, decide }: { result: RunResult; decide: Decide }) {
  return (
    <section>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Sitecore template</th>
              <th>Field</th>
              <th>Sitecore type</th>
              <th>Contentful type</th>
            </tr>
          </thead>
          <tbody>
            {result.mapping.map((r) => (
              <tr key={r.key}>
                <td>{r.template}</td>
                <td>{r.field}</td>
                <td>{r.sitecoreType}</td>
                <td>
                  <TypeSelect rowKey={r.key} result={result} decide={decide} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>Content models this produces</h2>
      {result.contentTypes.map((c) => (
        <details key={c.id}>
          <summary>
            {c.name} <code>{c.id}</code>, {c.fields.length} fields
          </summary>
          <pre>{JSON.stringify(c.fields, null, 2)}</pre>
        </details>
      ))}
    </section>
  );
}

function Compare({ result }: { result: RunResult }) {
  const [index, setIndex] = useState(0);
  const page = result.pages[index];
  const space = { entries: result.entries, assets: result.assets };
  const locale: Locale = page.locale;
  return (
    <section>
      <label className="row">
        Page
        <select value={index} onChange={(e) => setIndex(Number(e.target.value))}>
          {result.pages.map((p, i) => (
            <option key={p.route + p.locale} value={i}>
              {p.route} ({p.locale}) {p.differences.length ? '· differs' : '· matches'}
            </option>
          ))}
        </select>
      </label>
      {page.differences.length ? (
        <ul className="bad">
          {page.differences.map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      ) : (
        <p className="ok">Same text, headings, links, alt text and classes on both sides.</p>
      )}
      <div className="sides" onClick={(e) => e.preventDefault()}>
        <div>
          <h2>Today: Sitecore components</h2>
          <div className="preview">
            <SitecorePage id={page.id} locale={locale} />
          </div>
        </div>
        <div>
          <h2>After: Contentful components</h2>
          <div className="preview">
            <ContentfulPage space={space} id={contentfulId(page.id)} locale={locale} />
          </div>
        </div>
      </div>
    </section>
  );
}
