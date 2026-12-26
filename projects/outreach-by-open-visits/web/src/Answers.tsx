import { useState } from "react";
import type { Board, Talk } from "./api.ts";
import { count, RESULT, sortTalks } from "./words.ts";

interface Props { board: Board; busy: boolean; working: boolean; reader: { source: string; why: string } | null; read: (id: string, text: string) => Promise<boolean>; handled: (id: string) => void }

export function Answers({ board, busy, working, reader, read, handled }: Props) {
  const [id, setId] = useState("");
  const [text, setText] = useState("");
  const [tried, setTried] = useState("");
  const talks = sortTalks(board.talks), said = talks.filter((t) => t.talk.length), silent = talks.length - said.length;
  const who = board.talks.some((t) => t.id === id) ? id : (talks.find((t) => t.status === "texted") ?? talks[0])?.id ?? "";
  const mine = board.talks.find((t) => t.id === who);
  return (
    <section className="answers">
      <h2>What homeowners answered, and what the agent did</h2>
      {!talks.length ? <p className="soft">Nobody was texted yet. Send the first texts above, and the answers appear here.</p> : <>
        <p className="soft">{board.pending ? `${count(talks.filter((t) => !t.closed).length, "homeowner")} can still answer.` : `${said.length} answered and ${silent} stayed silent.`}
          {reader && (reader.source === "model" ? " A language model read the last replies, and the rules checked it." : ` Built-in rules read the last replies. ${reader.why}`)}</p>
        {said.length > 0 && <ul className="talks">{said.map((t) => <Row key={t.id} t={t} busy={busy} handled={() => handled(t.id)} />)}</ul>}
        <form onSubmit={async (e) => { e.preventDefault(); if (text.trim() && await read(who, text.trim())) { setText(""); setTried(who); setId(who); } }}>
          <h3>Write a reply yourself</h3>
          <div className="write">
            <label>From <select value={who} onChange={(e) => setId(e.target.value)}>{talks.map((t) => <option key={t.id} value={t.id}>{t.name}, {t.trade} {t.reason} ({RESULT[t.status].toLowerCase()})</option>)}</select></label>
            <label className="wide">Message <input value={text} maxLength={600} placeholder="stop by Wednesday after lunch" onChange={(e) => setText(e.target.value)} /></label>
            <button disabled={busy || !text.trim()}>{working ? "Reading…" : "Let the agent read it"}</button>
          </div>
          {mine && tried === who && <div className="last" role="status"><Row t={mine} busy={busy} /></div>}
        </form>
      </>}
    </section>
  );
}

function Row({ t, busy, handled }: { t: Talk; busy: boolean; handled?: () => void }) {
  const tone = t.urgent || t.status === "line" || t.status === "moved" ? "bad" : t.status === "person" ? "warn" : t.status === "booked" ? "good" : "";
  return (
    <li className={`talk ${tone}`}>
      <p className="name"><b>{t.name}</b><small>{t.trade}, {t.reason}</small></p>
      <div>{t.talk.map((x, i) => <div key={i} className="turn">{x.text && <p>"{x.text}"</p>}<p className="say">{x.say && `Agent: ${x.say}`}{x.note && <small> {x.note}</small>}</p></div>)}</div>
      <p className="result">{t.urgent ? "Call now" : RESULT[t.status]}{t.visit && <small>{t.visit}</small>}{handled && (t.urgent || t.status === "person") && <button className="link" disabled={busy} onClick={handled}>Office has called</button>}</p>
    </li>
  );
}
