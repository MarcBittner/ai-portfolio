import { useState } from "react";
import * as api from "./api";
import type { Shared } from "./App";
import { Steps } from "./DeskScreen";
import type { CheckAnswer, Question, State } from "./types";
import { verdicts } from "./view";

/** A real case from the log, so that the first press of Check has something to explain. */
function example(state: State): Question {
  const r = state.causes[0]?.example.read;
  return r ? { address: r.address, network: r.network, title: r.title, issued: r.issued, read: r.date } : { address: "", network: "", title: state.titles[0].id, issued: state.from, read: state.to };
}

export function CheckScreen({ state, fail, calm, start, keep }: Shared & { start?: Question; keep: (q: Question) => void }) {
  const [q, setQ] = useState<Question>(start ?? example(state));
  const [answer, setAnswer] = useState<CheckAnswer>();
  const [busy, setBusy] = useState(false);
  const set = (part: Partial<Question>) => { const next = { ...q, ...part }; setQ(next); keep(next); setAnswer(undefined); };
  const ask = async () => {
    calm();
    setBusy(true);
    try { setAnswer(await api.check(q)); } catch (e) { setAnswer(undefined); fail(e); } finally { setBusy(false); }
  };
  return (
    <>
      <h1>Why did this reader get that answer?</h1>
      <p className="lead">For a support ticket. The site, as published in version {state.version}, and the signed agreements each answer, step by step. The form starts with a case from the log.</p>
      <form className="form" onSubmit={(e) => { e.preventDefault(); void ask(); }}>
        <label>Reader's address <input value={q.address} onChange={(e) => set({ address: e.target.value })} placeholder="198.18.66.140" required /></label>
        <label>Owner of the network, if known <input value={q.network} list="networks" onChange={(e) => set({ network: e.target.value })} /></label>
        <datalist id="networks">{state.libraries.map((l) => <option key={l.id} value={l.name} />)}</datalist>
        <label>Title <select value={q.title} onChange={(e) => set({ title: e.target.value })}>{state.titles.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
        <label>Issue came out on <input type="date" value={q.issued} onChange={(e) => set({ issued: e.target.value })} required /></label>
        <label>Read on <input type="date" value={q.read} onChange={(e) => set({ read: e.target.value })} required /></label>
        <button className="main" disabled={busy}>Check</button>
      </form>
      {answer && <>
        <p className={`note ${verdicts[answer.verdict].tone}`}>{verdicts[answer.verdict].text}</p>
        <div className="pair">
          <Steps title="The site" decision={answer.live} open="opens it" shut="refuses" />
          <Steps title="The agreement" decision={answer.owed} open="says open" shut="says refuse" />
        </div>
      </>}
    </>
  );
}
