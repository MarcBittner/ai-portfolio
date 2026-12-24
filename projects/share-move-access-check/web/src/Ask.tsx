import { useEffect, useRef, useState } from "react";
import { call, last, type Answer, type Pick, type Report, type Setup } from "./model";

const QUESTIONS: [string, string, string][] = [
  ["d.mercer", "What happens to the survey team?", "Dale Mercer"], ["t.lowe", "What does Dale Mercer earn?", "Tess Lowe"],
  ["t.reyes", "What rates do we accept from contractors?", "Tom Reyes"], ["k.ness", "How is Tess Lowe rated?", "Kari Ness"],
];
type Both = { today: Answer; after: Answer };

export function Ask({ setup, pick, report, sample }: { setup: Setup; pick: Pick; report: Report; sample: boolean }) {
  const [login, setLogin] = useState(sample ? QUESTIONS[0][0] : pick.login);
  const [question, setQuestion] = useState(sample ? QUESTIONS[0][1] : "");
  const [got, setGot] = useState<Both | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const known = report.people.some((p) => p.login === login) ? login : pick.login;

  const ask = (who: string, what: string) => {
    const mine = ++turn.current;
    setBusy(true);
    call<Both>("ask", { ...setup, login: who, question: what })
      .then((r) => { if (mine === turn.current) { setGot(r); setError(""); } })
      .catch((e: Error) => { if (mine === turn.current) { setGot(null); setError(e.message); } })
      .finally(() => { if (mine === turn.current) setBusy(false); });
  };
  // An answer on the screen must belong to the plan on the screen.
  useEffect(() => { if (got) ask(known, question); }, [setup]);

  const change = () => { turn.current++; setGot(null); setBusy(false); };
  return (
    <section className="ask"><h2>What an assistant would tell them</h2>
      <p>Copilot can answer from any file a person can open. This page imitates that with the texts of its own file list. Ask as somebody and compare.</p>
      <form onSubmit={(e) => { e.preventDefault(); ask(known, question); }}>
        <label>Ask as<select value={known} onChange={(e) => { setLogin(e.target.value); change(); }}>{report.people.map((p) => <option key={p.login} value={p.login}>{p.name}{p.role ? `, ${p.role}` : ""}</option>)}</select></label>
        <label className="wide">Question<input value={question} maxLength={300} minLength={3} required onChange={(e) => { setQuestion(e.target.value); change(); }} /></label>
        <button className="main" disabled={busy}>Ask</button>
      </form>
      {sample && <p className="row try">{QUESTIONS.filter(([who]) => report.people.some((p) => p.login === who)).map(([who, what, name]) => <button key={who} onClick={() => { setLogin(who); setQuestion(what); ask(who, what); }}>{name}: {what}</button>)}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {busy && !got && <p className="note" role="status">Looking through the files...</p>}
      {got && <div className={`answers${busy ? " busy" : ""}`} aria-live="polite"><Said title="Today" a={got.today} /><Said title="After the move" a={got.after} leak={got.after.sources.some((s) => !got.today.sources.includes(s)) && got.after.text !== got.today.text} /></div>}
    </section>
  );
}

function Said({ title, a, leak }: { title: string; a: Answer; leak?: boolean }) {
  return (
    <div className={leak ? "leak" : ""}><small>{title}</small>
      <blockquote>{a.text || "I found nothing about this in the files you can open."}</blockquote>
      {a.sources.length > 0 && <ol>{a.sources.map((s) => <li key={s} title={s}>{last(s)}</li>)}</ol>}
      <p className="by">{a.by === "model" ? `Written by a language model (${a.label}) and checked against its files.` : a.by === "rules" ? `Not written by a model: sentences picked by fixed rules. ${a.reason}` : "Found by search alone. No model was asked."}</p>
    </div>
  );
}
