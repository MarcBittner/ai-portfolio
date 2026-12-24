import { useEffect, useState } from "react";
import { call } from "./api";
import { Talk } from "./Compare";
import type { Case, State, Step } from "./types";
import { asCaseText } from "./view";

const SAMPLES = ["vendo baterías de litio, las puedo enviar?", "mi caja pesaba 2 kilos y la registraron con 7", "hice la guía dos veces"];

export function Try({ state, next, onCases, onNotice }: {
  state: State; next: string; onCases: (c: Case[]) => void; onNotice: (t: string) => void;
}) {
  const [said, setSaid] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [both, setBoth] = useState<[Step[], Step[]]>([[], []]);
  const [problem, setProblem] = useState("");
  const [title, setTitle] = useState("");
  const [topic, setTopic] = useState("otro");
  const [outcome, setOutcome] = useState<"bot" | "human">("human");
  const [queue, setQueue] = useState("");
  const [limit, setLimit] = useState("3");
  const [critical, setCritical] = useState(false);

  useEffect(() => {
    if (!said.length) return setBoth([[], []]);
    let stale = false;
    Promise.all([state.published, state.draft].map((design) => call<Step[]>("/api/chat", { design, messages: said })))
      .then(([a, b]) => { if (!stale) { setBoth([a, b]); setProblem(""); } })
      .catch((e: Error) => { if (!stale) setProblem(e.message); });
    return () => { stale = true; };
  }, [said, state.published, state.draft]);

  const closed = said.length > 0 && both.every((s) => s.at(-1)?.kind === "handoff");
  const full = said.length >= 20;
  const send = (t: string) => { if (t.trim()) setSaid([...said, t.trim()]); setText(""); };
  async function keep() {
    const longest = both[0].length > both[1].length ? both[0] : both[1];
    const kept = longest.slice(0, 8);
    const name = topic === "otro" ? "otro" : state.draft.intents.find((i) => i.id === topic)?.name ?? "otro";
    try {
      const found = await call<Case[]>("/api/cases/parse", {
        design: state.draft, cases: state.cases,
        text: asCaseText(title.trim() || said[0].slice(0, 80), kept, name, topic === "otro" ? "human" : outcome, queue, Number(limit), critical),
      });
      onCases([...state.cases, ...found]);
      onNotice(`«${found[0].title}» ya está en la batería.`);
      setSaid([]); setTitle(""); setProblem("");
    } catch (e) { setProblem((e as Error).message); }
  }
  return (
    <>
      <section className="panel">
        <h2>Escribe como un cliente</h2>
        <p className="muted">El mismo mensaje va al bot publicado y al borrador.</p>
        {!said.length && <div className="row">{SAMPLES.map((s) => <button key={s} onClick={() => send(s)}>{s}</button>)}</div>}
        <form className="row" onSubmit={(e) => { e.preventDefault(); send(text); }}>
          <label>Mensaje<input value={text} maxLength={400} disabled={closed || full} onChange={(e) => setText(e.target.value)} /></label>
          <button className="primary" disabled={!text.trim() || closed || full}>Enviar</button>
          <button type="button" disabled={!said.length} onClick={() => setSaid([])}>Empezar de nuevo</button>
        </form>
        {closed && <p>Los dos bots ya transfirieron la conversación.</p>}
        {full && <p>Llegaste al límite de 20 mensajes.</p>}
        {problem && <p className="error" role="alert">{problem}</p>}
        {said.length > 0 && <div className="sides">
          <section><header><h4>Publicado {state.live}</h4></header><Talk steps={both[0]} design={state.published} /></section>
          <section><header><h4>Borrador {next}</h4></header><Talk steps={both[1]} design={state.draft} /></section>
        </div>}
      </section>
      {said.length > 0 && (
        <section className="panel">
          <h2>Guardar como prueba</h2>
          <div className="numbers">
            <label>Título<input value={title} maxLength={100} onChange={(e) => setTitle(e.target.value)} placeholder={said[0].slice(0, 60)} /></label>
            <label>Tema correcto<select value={topic} onChange={(e) => {
              setTopic(e.target.value);
              const i = state.draft.intents.find((x) => x.id === e.target.value);
              setOutcome(i?.action === "answer" ? "bot" : "human");
            }}><option value="otro">Fuera de alcance</option>{state.draft.intents.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</select></label>
            <label>Debe terminar con<select value={topic === "otro" ? "human" : outcome} disabled={topic === "otro"} onChange={(e) => setOutcome(e.target.value as "bot" | "human")}>
              <option value="bot">El bot</option><option value="human">Una persona</option></select></label>
            {(topic === "otro" || outcome === "human") && <>
              <label>Cola<input value={queue} maxLength={80} onChange={(e) => setQueue(e.target.value)} placeholder="La del tema" /></label>
              <label>Límite de mensajes<select value={limit} onChange={(e) => setLimit(e.target.value)}>{["1", "2", "3", "4", "5", "6"].map((n) => <option key={n}>{n}</option>)}</select></label></>}
          </div>
          <label className="check"><input type="checkbox" checked={critical} onChange={(e) => setCritical(e.target.checked)} />Es crítica: si empeora, no se publica</label>
          <button className="primary" disabled={!both[0].length} onClick={() => void keep()}>Agregar a la batería</button>
        </section>)}
    </>
  );
}
