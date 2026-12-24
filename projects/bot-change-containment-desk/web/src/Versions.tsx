import { download } from "./Cases";
import type { State, Version } from "./types";
import { pct } from "./view";

export function Versions({ state, onRollback }: { state: State; onRollback: (v: Version) => void }) {
  return (
    <section className="panel">
      <h2>Versiones publicadas</h2>
      <p className="muted">Regresar publica de inmediato el diseño anterior. La versión que falló queda como borrador si no tenías otro en curso.</p>
      <div className="scroll"><table className="cards">
        <thead><tr><th>Versión</th><th>Fecha</th><th>Nota</th><th>Resueltas</th><th>Contención falsa</th><th></th></tr></thead>
        <tbody>{[...state.versions].reverse().map((v) => (
          <tr key={v.name}>
            <td><b>{v.name}</b> {v.name === state.live && <span className="tag ok">En vivo</span>}</td>
            <td data-label="Fecha">{v.at ? new Date(v.at).toLocaleString("es-MX", { dateStyle: "medium", timeStyle: "short" }) : "Inicial"}</td>
            <td data-label="Nota">{v.note || "Sin nota"}</td>
            <td data-label="Resueltas">{v.summary ? `${v.summary.resolved} de ${v.summary.total} (${pct(v.summary.resolved, v.summary.total)})` : "Sin medir al publicar"}</td>
            <td data-label="Contención falsa">{v.summary ? v.summary.false_containment : "Sin medir"}</td>
            <td className="row">
              {v.name !== state.live && <button onClick={() => onRollback(v)}>Volver a {v.name}</button>}
              {v.release && <button onClick={() => download(`nota-${v.name}.md`, v.release)}>Nota de versión</button>}
              <button onClick={() => download(`bot-${v.name}.json`, JSON.stringify(v.design, null, 2))}>Diseño JSON</button>
            </td>
          </tr>))}</tbody>
      </table></div>
    </section>
  );
}
