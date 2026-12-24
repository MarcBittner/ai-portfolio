import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { AREAS, CONNECTORS } from '../src/core/data.ts';
import { APPROVERS, AUTHOR, STAGES, areaOf, design, flowSteps, manifest, review, type Solution } from '../src/core/engine.ts';
import './style.css';

const TABS = ['1. Requisito', '2. Gobierno', '3. Probar el agente', '4. Publicar'];
const GROUPS = { empresa: 'Empresa', 'no-empresa': 'No empresa', bloqueado: 'Bloqueado' };

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error('El servidor no ha respondido. Vuelve a intentarlo.');
  return res.json();
}

interface Answer { q: string; text: string; origin: string; source?: { id: string; doc: string; text: string } }
interface Result { q: string; expect: string; got: string; source: string | null; ok: boolean }

function App() {
  const [areaId, setAreaId] = useState(AREAS[0].id);
  const [requirement, setRequirement] = useState(AREAS[0].requirement);
  const [solution, setSolution] = useState<Solution | null>(null);
  const [tab, setTab] = useState(0);
  const [stage, setStage] = useState(0);
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [results, setResults] = useState<Result[] | null>(null);
  const [question, setQuestion] = useState('');
  const [approver, setApprover] = useState(AUTHOR);
  const [log, setLog] = useState<string[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => setError(''), [tab]);

  const reset = () => { setStage(0); setResults(null); setAnswers([]); setLog([]); };
  const change = (patch: Partial<Solution>) => { setSolution((s) => (s ? { ...s, ...patch } : s)); reset(); };
  const pick = (id: string) => { setAreaId(id); setRequirement(areaOf(id).requirement); setSolution(null); setTab(0); reset(); };

  async function run(work: () => Promise<void>) {
    setBusy(true); setError('');
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  const ask = (q: string) => run(async () => {
    if (!q.trim()) return;
    const a = await post<Omit<Answer, 'q'>>('/api/ask', { solution, question: q });
    setAnswers((list) => [{ q, ...a }, ...list].slice(0, 6));
    setQuestion('');
  });
  const test = () => run(async () => setResults((await post<{ results: Result[] }>('/api/tests', { solution })).results));
  const promote = () => run(async () => {
    const r = await post<{ ok: boolean; reasons: string[]; stage: number }>('/api/promote', { solution, from: stage, approver });
    setStage(r.stage);
    setLog((l) => [r.ok ? `Publicado en ${STAGES[r.stage]}.` : `Rechazado en ${STAGES[stage]}: ${r.reasons.join(' ')}`, ...l]);
  });
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(manifest(solution!, stage), null, 2)], { type: 'application/json' }));
    const a = document.createElement('a');
    a.href = url; a.download = `agente-${solution!.areaId}.json`; a.click();
    URL.revokeObjectURL(url);
  };

  const findings = solution ? review(solution) : [];
  const area = areaOf(areaId);

  return (
    <main>
      <header>
        <h1>Del requisito de negocio al agente en producción</h1>
        <p>
          Mesa de trabajo para agentes de Copilot Studio y flujos de Power Platform en una gestora de activos:
          diseño, directiva de datos (DLP), permisos, pruebas y paso entre entornos.
        </p>
        <p className="note">Simula esas reglas; no se conecta a Microsoft 365. Datos inventados.</p>
      </header>
      <nav>
        {TABS.map((t, i) => (
          <button key={t} className={tab === i ? 'on' : ''} disabled={i > 0 && !solution} onClick={() => setTab(i)}>{t}</button>
        ))}
      </nav>
      {error && <p className="bad" role="alert">{error}</p>}

      {tab === 0 && (
        <section>
          <label>Caso de ejemplo
            <select value={areaId} onChange={(e) => pick(e.target.value)}>
              {AREAS.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </label>
          <label>Lo que pide el negocio
            <textarea rows={5} value={requirement} maxLength={1000} onChange={(e) => { setRequirement(e.target.value); setSolution(null); reset(); }} />
          </label>
          <button className="primary" onClick={() => setSolution(design(areaId, requirement))}>Diseñar agente</button>
          {solution && (
            <div className="grid">
              <div>
                <h2>Flujo propuesto</h2>
                <ol>{flowSteps(solution).map((s) => <li key={s}>{s}</li>)}</ol>
              </div>
              <div>
                <h2>Fuentes de conocimiento</h2>
                <ul>{solution.connectors.includes('sharepoint') ? area.passages.map((p) => <li key={p.id}>{p.id} · {p.doc}</li>) : <li>Ninguna</li>}</ul>
                <h2>Tabla en Dataverse</h2>
                <p>{solution.connectors.includes('dataverse') ? `${area.table}: ${area.columns.join(', ')}` : 'Ninguna'}</p>
              </div>
            </div>
          )}
        </section>
      )}

      {tab === 1 && solution && (
        <section>
          <h2>Incidencias: {findings.length}</h2>
          {findings.length === 0 && <p className="good">La solución cumple la directiva. Puedes probarla.</p>}
          {findings.map((f) => (
            <p key={f.text} className="bad"><b>{f.rule}.</b> {f.text} <i>{f.fix}</i></p>
          ))}
          <div className="row">
            <label className="check">
              <input type="checkbox" checked={solution.approval} onChange={(e) => change({ approval: e.target.checked })} /> Paso de aprobación humana
            </label>
            <label>Compartido con
              <select value={solution.audience} onChange={(e) => change({ audience: e.target.value as Solution['audience'] })}>
                <option value="equipo">Solo el equipo autorizado</option>
                <option value="empresa">Toda la empresa</option>
              </select>
            </label>
          </div>
          <div className="scroll">
            <table>
              <thead><tr><th>Usar</th><th>Conector</th><th>Grupo DLP</th></tr></thead>
              <tbody>
                {CONNECTORS.map((c) => (
                  <tr key={c.id}>
                    <td><input type="checkbox" aria-label={c.name} checked={solution.connectors.includes(c.id)}
                      onChange={(e) => change({ connectors: e.target.checked ? [...solution.connectors, c.id] : solution.connectors.filter((x) => x !== c.id) })} /></td>
                    <td>{c.name}</td>
                    <td><span className={`tag ${c.group}`}>{GROUPS[c.group]}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === 2 && solution && (
        <section>
          <div className="row">
            {area.tests.filter((_, i) => [0, 3, 4].includes(i)).map((t) => (
              <button key={t.q} disabled={busy} onClick={() => ask(t.q)}>{t.q}</button>
            ))}
          </div>
          <form onSubmit={(e) => { e.preventDefault(); ask(question); }} className="row">
            <input value={question} maxLength={300} placeholder="Escribe una pregunta al agente" aria-label="Pregunta" onChange={(e) => setQuestion(e.target.value)} />
            <button disabled={busy}>Preguntar</button>
          </form>
          {busy && <p className="note">Consultando…</p>}
          {answers.map((a, i) => (
            <article key={answers.length - i}>
              <p><b>{a.q}</b></p>
              <p>{a.text}</p>
              {a.source && <p className="note">Fuente {a.source.id}, {a.source.doc}: «{a.source.text}»</p>}
              <p className="note">{a.origin}</p>
            </article>
          ))}
          <h2>Pruebas de aceptación</h2>
          <button className="primary" disabled={busy} onClick={test}>Ejecutar pruebas</button>
          {results && (
            <>
              <p className={results.every((r) => r.ok) ? 'good' : 'bad'}>{results.filter((r) => r.ok).length} de {results.length} superadas</p>
              <div className="scroll">
                <table>
                  <thead><tr><th>Pregunta</th><th>Esperado</th><th>Obtenido</th><th>Fuente</th><th>Resultado</th></tr></thead>
                  <tbody>
                    {results.map((r) => (
                      <tr key={r.q}><td>{r.q}</td><td>{r.expect.replace('accion', 'acción')}</td><td>{r.got.replace('accion', 'acción')}</td><td>{r.source ?? '—'}</td><td>{r.ok ? 'Pasa' : 'Falla'}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}

      {tab === 3 && solution && (
        <section>
          <div className="stages">
            {STAGES.map((s, i) => <span key={s} className={i <= stage ? 'on' : ''}>{s}</span>)}
          </div>
          <label>Quién aprueba
            <select value={approver} onChange={(e) => setApprover(e.target.value)}>
              {APPROVERS.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </label>
          <div className="row">
            <button className="primary" disabled={busy || stage === 2} onClick={promote}>
              {stage === 2 ? 'En producción' : `Publicar en ${STAGES[stage + 1]}`}
            </button>
            <button onClick={download}>Descargar manifiesto de la solución</button>
          </div>
          <ul>{log.map((l, i) => <li key={log.length - i} className={l.startsWith('Publicado') ? 'good' : 'bad'}>{l}</li>)}</ul>
        </section>
      )}
    </main>
  );
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
