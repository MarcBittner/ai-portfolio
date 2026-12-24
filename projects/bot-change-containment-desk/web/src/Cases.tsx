import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Compare, Tag } from "./Compare";
import type { Case, Report, State } from "./types";
import { good, topicName } from "./view";

const EXAMPLE = `# Ajuste de peso que no reconoce
Cliente: me hicieron un ajuste por peso y mi caja era chica
Cliente: ese cobro de kilos está mal
Guía: 482913370215
Esperado: Cobro por sobrepeso / persona
Cola: Facturación
Límite: 4
Crítico: sí`;
const FILTERS = { all: "Todas", worse: "Empeoran", better: "Mejoran", failing: "Fallan en el borrador", critical: "Críticas" };

export function download(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function Cases({ state, report, next, onCases, onError, onNotice }: {
  state: State; report: Report; next: string; onCases: (c: Case[]) => void; onError: (t: string) => void; onNotice: (t: string) => void;
}) {
  const [filter, setFilter] = useState<keyof typeof FILTERS>("all");
  const [open, setOpen] = useState("");
  const [text, setText] = useState("");
  const [problem, setProblem] = useState("");
  const results = new Map(report.cases.map((r) => [r.id, r]));
  const rows = state.cases.filter((c) => {
    const r = results.get(c.id);
    if (!r) return false;
    return filter === "all" || (filter === "critical" ? c.critical : filter === "failing" ? !good(r.draft.grade) : r.status === filter);
  });
  const item = state.cases.find((c) => c.id === open), result = results.get(open), ready = Boolean(item && result);
  const panel = useRef<HTMLElement>(null), box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { if (ready) panel.current?.scrollIntoView({ behavior: "smooth" }); }, [open, ready]);
  async function add() {
    try {
      const found = await call<Case[]>("/api/cases/parse", { design: state.draft, cases: state.cases, text });
      onCases([...state.cases, ...found]);
      setText(""); setProblem(""); setFilter("all"); setOpen(found[0].id);
      onNotice(found.length === 1 ? "Se agregó 1 conversación a la batería." : `Se agregaron ${found.length} conversaciones a la batería.`);
    } catch (e) { setProblem((e as Error).message); }
  }
  return (
    <>
      <section className="panel">
        <h2>Batería de conversaciones</h2>
        <p className="muted">Un cliente simulado dice lo suyo, contesta lo que el bot pregunta y se va cuando ya no tiene otra forma de decirlo. Toca un título para leerla abajo.</p>
        <div className="row">
          <label>Ver<select value={filter} onChange={(e) => setFilter(e.target.value as keyof typeof FILTERS)}>
            {Object.entries(FILTERS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          <button onClick={async () => {
            try { download("bateria.txt", (await call<{ text: string }>("/api/cases/export", { design: state.draft, cases: state.cases })).text); } catch (e) { onError((e as Error).message); }
          }}>Descargar batería</button>
          <button onClick={() => box.current?.focus()}>Agregar las tuyas</button>
        </div>
        <div className="scroll"><table className="cards">
          <thead><tr><th>Conversación</th><th>Tema</th><th>Debe terminar</th><th>Publicado {state.live}</th><th>Borrador {next}</th><th>Crítica</th><th></th></tr></thead>
          <tbody>
            {rows.map((c) => {
              const r = results.get(c.id)!;
              return (
                <tr key={c.id} className={c.id === open ? "on" : ""}>
                  <td className="wide"><button className="link" onClick={() => setOpen(c.id === open ? "" : c.id)}>{c.title}</button></td>
                  <td className="brief" data-label="Tema">{topicName(state.draft, c.intent)}</td><td className="brief" data-label="Debe terminar">{c.outcome === "bot" ? "Bot" : c.queue}</td>
                  <td data-label={`Publicado ${state.live}`}><Tag grade={r.published.grade} /></td><td data-label={`Borrador ${next}`}><Tag grade={r.draft.grade} /></td>
                  <td data-label="Crítica"><input type="checkbox" aria-label={`Crítica: ${c.title}`} checked={c.critical}
                    onChange={(e) => onCases(state.cases.map((x) => (x.id === c.id ? { ...x, critical: e.target.checked } : x)))} /></td>
                  <td><button aria-label={`Quitar ${c.title}`} onClick={() => onCases(state.cases.filter((x) => x.id !== c.id))}>Quitar</button></td>
                </tr>);
            })}
          </tbody>
        </table></div>
        {rows.length === 0 && <p className="muted">Ninguna conversación con este filtro.</p>}
      </section>
      {item && result && (
        <section className="panel" ref={panel}><Compare item={item} result={result}
          published={state.published} draft={state.draft} live={state.live} next={next} /></section>)}
      <section className="panel">
        <h2>Agregar conversaciones auditadas</h2>
        <p className="muted">Una línea en blanco separa cada conversación. Los correos y teléfonos se ocultan. El servidor no guarda el texto.</p>
        <label>Conversaciones<textarea ref={box} rows={9} value={text} maxLength={60000} onChange={(e) => { setText(e.target.value); setProblem(""); }} /></label>
        {problem && <p className="error" role="alert">{problem}</p>}
        <div className="row"><button className="primary" disabled={!text.trim()} onClick={() => void add()}>Agregar a la batería</button>
          <button onClick={() => { setText(EXAMPLE); setProblem(""); }}>Poner un ejemplo</button></div>
      </section>
    </>
  );
}
