import { useRef, useState } from "react";
import { call } from "./api";
import { NumberBox, TextBox } from "./fields";
import type { Case, Design, Intent, Report, Slot, Suggestion, Suggestions } from "./types";
import { good, SLOT, slug } from "./view";

const lines = (t: string) => t.split("\n").map((x) => x.trim()).filter(Boolean);

export function Editor({ draft, cases, report, topic, onTopic, onChange, onError }: {
  draft: Design; cases: Case[]; report: Report | null; topic: string; onTopic: (id: string) => void;
  onChange: (d: Design) => void; onError: (text: string) => void;
}) {
  const [ideas, setIdeas] = useState<(Suggestions & { topic: string }) | null>(null);
  const [phrase, setPhrase] = useState("");
  const [tried, setTried] = useState<Suggestion | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState("");
  const it = draft.intents.find((i) => i.id === topic) ?? draft.intents[0];
  const save = (patch: Partial<Intent>) =>
    onChange({ ...draft, intents: draft.intents.map((i) => (i.id === it.id ? { ...i, ...patch } : i)) });
  const failing = (id: string) => report?.cases.filter((r) => !good(r.draft.grade) && cases.find((c) => c.id === r.id)?.intent === id).length ?? 0;
  const form = useRef<HTMLDivElement>(null);
  const go = (id: string) => {
    onTopic(id); setIdeas(null); setTried(null); setPhrase("");
    // On a phone the topic opens below the list.
    if (matchMedia("(max-width: 860px)").matches) requestAnimationFrame(() => form.current?.querySelector("section")?.scrollIntoView({ behavior: "smooth" }));
  };
  const add = (p: string) => {
    if (it.phrases.length >= 40) return onError("Un tema admite hasta 40 frases.");
    if (!it.phrases.includes(p)) save({ phrases: [...it.phrases, p] });
  };

  async function propose() {
    setBusy("ideas");
    try {
      setIdeas({ ...(await call<Suggestions>("/api/suggest", { design: draft, intent: it.id, cases })), topic: it.id });
    } catch (e) { onError((e as Error).message); }
    setBusy("");
  }
  async function tryOne() {
    if (!phrase.trim()) return;
    setBusy("try");
    try {
      const r = await call<Suggestion>("/api/try-phrase", { design: draft, intent: it.id, cases, phrase });
      setTried(r);
    } catch (e) { onError((e as Error).message); }
    setBusy("");
  }
  function create() {
    if (!name.trim()) return;
    if (draft.intents.length >= 16) return onError("El bot admite hasta 16 temas.");
    const id = slug(name, draft.intents.map((i) => i.id));
    onChange({
      ...draft, intents: [...draft.intents, {
        id, name: name.trim(), phrases: [name.trim()], slots: [], action: "handoff", queue: "Atención general",
        reply: "Te paso con una persona que puede ayudarte.", facts: [],
      }],
    });
    setName("");
    go(id);
  }

  return (
    <div className="editor" ref={form}>
      <nav className="topics" aria-label="Temas del bot">
        <h2>Temas</h2>
        <ul>{draft.intents.map((i) => (
          <li key={i.id}><button aria-pressed={i.id === it.id} onClick={() => go(i.id)}>{i.name}
            {failing(i.id) > 0 && <span className="tag mid">{failing(i.id)} {failing(i.id) === 1 ? "falla" : "fallan"}</span>}</button></li>))}
        </ul>
        <form onSubmit={(e) => { e.preventDefault(); create(); }}>
          <label>Tema nuevo<input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} placeholder="Envío al extranjero" /></label>
          <button disabled={!name.trim()}>Crear tema</button>
        </form>
      </nav>

      <section className="panel" key={it.id}>
        <h2>{it.name}</h2>
        <div className="numbers">
          <TextBox label="Nombre" value={it.name} max={60} onSave={(v) => save({ name: v })} />
          <label>Quién resuelve
            <select value={it.action} onChange={(e) => save({ action: e.target.value as Intent["action"] })}>
              <option value="answer">El bot responde</option><option value="handoff">Una persona</option>
            </select></label>
          {it.action === "handoff" && <TextBox label="Cola" value={it.queue} max={80} onSave={(v) => save({ queue: v })} />}
        </div>
        <fieldset><legend>Datos que pide antes</legend>
          {(Object.keys(SLOT) as Slot[]).map((s) => (
            <label key={s} className="check"><input type="checkbox" checked={it.slots.includes(s)}
              onChange={(e) => save({ slots: e.target.checked ? [...it.slots, s] : it.slots.filter((x) => x !== s) })} />{SLOT[s]}</label>))}
        </fieldset>
        <TextBox label="Respuesta" rows={3} value={it.reply} onSave={(v) => save({ reply: v })}
          hint={it.slots.length ? `Puede usar ${it.slots.map((s) => `{${s}}`).join(", ")}.` : undefined} />
        <TextBox label="Política del tema, un hecho por línea" rows={3} optional max={2000} value={it.facts.join("\n")}
          onSave={(v) => save({ facts: lines(v) })} hint="Toda cifra, plazo o promesa de la respuesta debe estar aquí." />

        <h3>Frases de ejemplo</h3>
        <ul className="phrases">{it.phrases.map((p) => (
          <li key={p}>{p}<button disabled={it.phrases.length === 1} aria-label={`Quitar ${p}`} onClick={() => save({ phrases: it.phrases.filter((x) => x !== p) })}>Quitar</button></li>))}
        </ul>
        <form className="row" onSubmit={(e) => { e.preventDefault(); void tryOne(); }}>
          <label>Frase nueva<input value={phrase} maxLength={200} onChange={(e) => { setPhrase(e.target.value); setTried(null); }} placeholder="Como la diría un cliente" /></label>
          <button disabled={busy !== "" || !phrase.trim()}>Probar frase</button>
        </form>
        {tried && <ul className="ideas"><Idea s={tried} force onAdd={() => { add(tried.phrase); setTried(null); setPhrase(""); }} /></ul>}

        <button className="primary" disabled={busy !== ""} onClick={() => void propose()}>{busy === "ideas" ? "Probando contra la batería…" : "Proponer frases"}</button>
        {ideas && ideas.topic === it.id && (
          <div className="proposal">
            <p><b>{ideas.source === "model" ? `Propuestas del modelo ${ideas.label}` : "Propuestas por reglas"}</b>{" "}
              {ideas.source === "model" ? "Cada una se probó sola contra la batería." : `${ideas.note} Salen de un glosario de sinónimos y se prueban igual.`}</p>
            {ideas.phrases.length === 0 && <p>El glosario no tiene sinónimos para este tema. Escribe una frase y pruébala.</p>}
            <ul className="ideas">{ideas.phrases.map((s) => it.phrases.includes(s.phrase)
              ? <li key={s.phrase} className="ok"><div><b>{s.phrase}</b><p>Agregada al borrador.</p></div></li>
              : <Idea key={s.phrase} s={s} onAdd={() => add(s.phrase)} />)}</ul>
          </div>)}
        {draft.intents.length > 2 && <button className="danger" onClick={() => { onChange({ ...draft, intents: draft.intents.filter((i) => i.id !== it.id) }); go(""); }}>Eliminar tema</button>}
      </section>

      <section className="panel">
        <h2>Reglas de la conversación</h2>
        <NumberBox label="Umbral de confianza" value={draft.threshold} min={0.05} max={0.95} onSave={(v) => onChange({ ...draft, threshold: v })} />
        <p className="muted">Por debajo, el bot dice que no entendió. Más bajo contesta más y se equivoca más.</p>
        <NumberBox label="Margen entre temas" value={draft.margin} min={0} max={0.5} onSave={(v) => onChange({ ...draft, margin: v })} />
        <p className="muted">Si dos temas quedan más cerca que esto, el bot pregunta cuál.</p>
        <NumberBox label="Intentos de aclarar" value={draft.max_fallbacks} min={0} max={5} whole onSave={(v) => onChange({ ...draft, max_fallbacks: v })} />
        <NumberBox label="Intentos para pedir un dato" value={draft.max_slot_retries} min={0} max={5} whole onSave={(v) => onChange({ ...draft, max_slot_retries: v })} />
        <p className="muted">Al agotarlos, el cliente pasa con una persona.</p>
        <TextBox label="Palabras de alerta, una por línea" rows={5} optional max={2000} value={draft.alert_words.join("\n")}
          onSave={(v) => onChange({ ...draft, alert_words: [...new Set(lines(v))] })} hint="Pasan de inmediato con una persona, antes de clasificar." />
        <TextBox label="Cola de alerta" value={draft.alert_queue} max={80} onSave={(v) => onChange({ ...draft, alert_queue: v })} />
      </section>
    </div>
  );
}

function Idea({ s, force, onAdd }: { s: Suggestion; force?: boolean; onAdd: () => void }) {
  return (
    <li className={s.ok ? "ok" : "bad"}>
      <div><b>{s.phrase}</b><p>{s.ok ? "" : "Rechazada. "}{s.reason}</p></div>
      {(s.ok || force) && <button onClick={onAdd}>{s.ok ? "Agregar" : "Agregar de todos modos"}</button>}
    </li>
  );
}
