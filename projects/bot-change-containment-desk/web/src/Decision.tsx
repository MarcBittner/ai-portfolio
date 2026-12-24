import { useEffect, useRef, useState } from "react";
import { Compare, Tag } from "./Compare";
import { NumberBox } from "./fields";
import type { Report, State, Summary } from "./types";
import { firstToRead, headline, money, nextStep, parts, pct, plural, topicName } from "./view";

function Bar({ name, s }: { name: string; s: Summary }) {
  const all = parts(s);
  return (
    <div className="bar">
      <div className="barhead"><b>{name}</b><span>Contención del tablero <b className="big">{pct(s.contained, s.total)}</b></span></div>
      <div className="stack" role="img" aria-label={all.map((p) => `${p.label}: ${p.n}`).join(", ")}>
        {all.filter((p) => p.n > 0).map((p) => <span key={p.key} className={p.key} style={{ flexGrow: p.n }} title={`${p.label}: ${p.n}`}>{p.n}</span>)}
      </div>
      <div className="under"><i style={{ width: `${(100 * s.contained) / (s.total || 1)}%` }} />{s.contained} retenidas = {s.resolved} resueltas + {s.false_containment} falsas</div>
    </div>
  );
}

const STATE = { ok: "Cumple", warn: "Aviso", block: "Impide" };

export function Decision({ state, report, next, busy, onUndo, onPublish, onSettings }: {
  state: State; report: Report; next: string; busy: boolean; onUndo: (key: string) => void;
  onPublish: (note: string) => void; onSettings: (s: State["settings"]) => void;
}) {
  const [open, setOpen] = useState("");
  const [note, setNote] = useState("");
  const byId = new Map(state.cases.map((c) => [c.id, c]));
  const shown = report.cases.find((c) => c.id === open) ? open : firstToRead(report, state.cases);
  const signature = report.cases.map((c) => c.status + c.draft.grade).join();
  // After an edit the most telling conversation can be another one.
  useEffect(() => setOpen(""), [signature]);
  const h = headline(report, state.live, next);
  const step = nextStep(report);
  const talk = useRef<HTMLDivElement>(null);
  const read = (id: string, always: boolean) => {
    setOpen(id);
    // On a phone, and from the rules, the conversation is out of sight.
    if (always || matchMedia("(max-width: 860px)").matches) requestAnimationFrame(() => talk.current?.scrollIntoView({ behavior: "smooth" }));
  };
  const moved = report.cases.filter((c) => c.status !== "same");
  const order = { worse: 0, better: 1, same: 2 };
  const list = moved.length ? [...moved].sort((a, b) => order[a.status] - order[b.status]) : report.cases.filter((c) => !c.draft.grade.startsWith("ok_"));
  const current = report.cases.find((c) => c.id === shown);
  const s = state.settings;
  const name = (ids: string[]) => ids.map((id) => byId.get(id)?.title ?? id).join("; ");
  return (
    <>
      <p className="intro"><b>Para quien diseña el chatbot de atención a clientes.</b> Antes de publicar un cambio, aquí se repiten {report.draft.total} conversaciones
        de prueba con el bot publicado ({state.live}) y con tu borrador ({next}). Verás si el cambio resuelve más o solo retiene clientes sin ayudarles.</p>
      <section className={`verdict ${report.verdict}`}>
        <div><h1>{h.title}</h1><p>{h.text}</p>{step.text && <p className="step">{step.text}</p>}</div>
        {report.verdict !== "unchanged" && (
          <div className="publish">
            {report.verdict === "ready" && <label>Nota de la versión<input value={note} maxLength={400} onChange={(e) => setNote(e.target.value)} placeholder="Qué cambia y por qué" /></label>}
            {step.key && <button className="primary" disabled={busy} onClick={() => onUndo(step.key)}>Deshacer «{step.label}»</button>}
            <button className={step.key ? "" : "primary"} disabled={busy || report.verdict !== "ready"} onClick={() => { onPublish(note); setNote(""); }}>Publicar {next}</button>
          </div>)}
      </section>

      <div className="two">
        <section className="panel">
          <h2>Lo que dice el tablero y lo que pasa</h2>
          <Bar name={`Publicado ${state.live}`} s={report.published} />
          <Bar name={`Borrador ${next}`} s={report.draft} />
          <ul className="legend">{parts(report.draft).map((p) => <li key={p.key}><i className={p.key} />{p.label}</li>)}</ul>
          <p className="muted">{report.draft.total} conversaciones de prueba. Son casos contados, no una muestra estadística.</p>
        </section>

        <section className="panel">
          <h2>{report.verdict === "blocked" ? "Qué cambio tiene la culpa" : "Qué hace cada cambio"}</h2>
          {report.changes.length === 0 && <p className="muted">El borrador no tiene cambios.</p>}
          <ul className="changes">
            {report.changes.map((c) => (
              <li key={c.key}>
                <div>
                  <b>{c.label}</b>
                  <p><del>{c.before}</del> <ins>{c.after}</ins></p>
                  <p className={c.breaks.length || c.advice.startsWith("Corrige") ? "advice bad" : "advice"} title={name(c.breaks)}>{c.advice}</p>
                </div>
                <button disabled={busy} onClick={() => onUndo(c.key)} aria-label={`Deshacer ${c.label}`}>Deshacer</button>
              </li>))}
          </ul>
          {report.combined.length > 0 && <p className="advice bad">Por la combinación de varios cambios: {name(report.combined)}.</p>}
        </section>
      </div>

      <section className="panel">
        <h2>{moved.length ? `${plural(moved.length, "conversación termina", "conversaciones terminan")} distinto` : list.length ? "Ninguna cambia. Estas siguen fallando" : "Todas las conversaciones terminan bien"}</h2>
        <div className="read">
          <ul className="pick">
            {list.map((c) => (
              <li key={c.id}>
                <button aria-pressed={c.id === shown} onClick={() => read(c.id, false)}>
                  <span className={`mark ${c.status}`}>{c.status === "worse" ? "Empeora" : c.status === "better" ? "Mejora" : "Pendiente"}</span>
                  <span>{byId.get(c.id)?.title}{byId.get(c.id)?.critical && <em> crítica</em>}</span>
                  <Tag grade={c.draft.grade} />
                </button>
              </li>))}
          </ul>
          {current && byId.get(shown) && list.length > 0 && (
            <div ref={talk}><Compare key={shown} item={byId.get(shown)!} result={current} published={state.published} draft={state.draft} live={state.live} next={next} /></div>)}
        </div>
      </section>

      <div className="two">
        <section className="panel">
          <h2>Reglas para publicar</h2>
          <ul className="rules">
            {report.checks.map((c) => (
              <li key={c.id} className={c.state}>
                <span className="state">{STATE[c.state]}</span>
                <div><b>{c.label}</b><p>{c.detail}</p>
                  {c.cases.length > 0 && <p className="links">{c.cases.map((id) => <button key={id} onClick={() => read(id, true)}>{byId.get(id)?.title}</button>)}</p>}
                </div>
              </li>))}
          </ul>
        </section>

        <section className="panel">
          <h2>Costos y tolerancia</h2>
          <p>Costo al mes: <b>{money(report.published.cost)}</b> publicado, <b>{money(report.draft.cost)}</b> borrador.</p>
          <div className="numbers">
            <NumberBox label="Costo de una transferencia ($)" value={s.transfer_cost} min={0} max={100000} onSave={(v) => onSettings({ ...s, transfer_cost: v })} />
            <NumberBox label="Costo de una contención falsa ($)" value={s.false_cost} min={0} max={100000} onSave={(v) => onSettings({ ...s, false_cost: v })} />
            <NumberBox label="Extra si llega tarde o a otra cola ($)" value={s.rework_cost} min={0} max={100000} onSave={(v) => onSettings({ ...s, rework_cost: v })} />
            <NumberBox label="No críticas que aceptas empeorar" value={s.max_regressions} min={0} max={50} whole onSave={(v) => onSettings({ ...s, max_regressions: v })} />
          </div>
          <details>
            <summary>Conversaciones al mes por tema</summary>
            <p className="muted">Cada caso de la batería pesa su parte del volumen de su tema.</p>
            <div className="numbers">
              {[...state.draft.intents.map((i) => i.id), "otro"].map((id) => (
                <NumberBox key={id} label={topicName(state.draft, id)} value={s.volumes[id] ?? 0} min={0} max={10000000} whole
                  onSave={(v) => onSettings({ ...s, volumes: { ...s.volumes, [id]: v } })} />))}
            </div>
          </details>
        </section>
      </div>
    </>
  );
}
