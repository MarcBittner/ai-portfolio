import type { Case, CaseResult, Design, Result, Step } from "./types";
import { good, GRADE, topicName } from "./view";

export function Tag({ grade }: { grade: Result["grade"] }) {
  const tone = good(grade) ? "ok" : grade === "false_containment" ? "bad" : "mid";
  return <span className={`tag ${tone}`}>{GRADE[grade]}</span>;
}

const KIND: Record<Step["kind"], string> = {
  ask_slot: "Pide dato", slot_retry: "Repite la pregunta", clarify: "Pide elegir", fallback: "No entendió",
  answer: "Respondió", handoff: "Transfirió",
};

export function Talk({ steps, design }: { steps: Step[]; design: Design }) {
  return (
    <ol className="talk">
      {steps.map((s, i) => (
        <li key={i}>
          <p className="said customer">{s.user}</p>
          <p className="said bot">{s.reply}</p>
          <details>
            <summary><b>{KIND[s.kind]}{s.intent && s.kind !== "handoff" ? ` · ${topicName(design, s.intent)}` : ""}</b> {s.why}</summary>
            {s.scores.length > 0 && (
              <div className="scroll"><table>
                <thead><tr><th>Tema</th><th>Confianza</th><th>Frase más parecida</th><th>Palabras en común</th></tr></thead>
                <tbody>{s.scores.map((x) => (
                  <tr key={x.intent}><td>{topicName(design, x.intent)}</td><td className="num">{x.score.toFixed(2)}</td>
                    <td>{x.phrase || "ninguna"}</td><td>{x.shared.join(", ") || "ninguna"}</td></tr>))}</tbody>
              </table></div>)}
          </details>
        </li>))}
    </ol>
  );
}

export function Compare({ item, result, published, draft, live, next }: {
  item: Case; result: CaseResult; published: Design; draft: Design; live: string; next: string;
}) {
  const wanted = item.outcome === "bot" ? `que el bot resuelva «${topicName(draft, item.intent)}»`
    : `una persona de ${item.queue || "Atención general"} en ${item.max_turns} ${item.max_turns === 1 ? "mensaje" : "mensajes"} o menos`;
  return (
    <article className="compare">
      <h3>{item.title} {item.critical && <span className="tag critical">Crítica</span>}</h3>
      <p className="muted">Debía terminar con {wanted}.</p>
      <div className="sides">
        {([["Publicado", live, result.published, published], ["Borrador", next, result.draft, draft]] as const).map(([name, v, r, d]) => (
          <section key={name}>
            <header><h4>{name} {v}</h4><Tag grade={r.grade} /></header>
            <p className="reason">{r.reason}</p>
            <Talk steps={r.steps} design={d} />
          </section>))}
      </div>
    </article>
  );
}
