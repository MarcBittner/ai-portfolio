import { useState } from "react";
import { post, Problem } from "./api";
import type { Notice } from "./App";
import type { Draft, Message, Outcome, RecordRow, Sent, View, Workspace } from "./types";
import { age, author, BUTTON, outcome, PLAY, title } from "./view";

interface Props {
  m: Message; view: View; busy: boolean; workspace: () => Workspace; act: (a: object) => Promise<void>;
  run: (step: () => Promise<void>) => Promise<void>; show: (w: Workspace, v: View) => void; say: (n: Notice | null) => void;
}
const NEWS = [
  { id: "", label: "Nothing happens" }, { id: "ticket", label: "A P1 ticket opens at the company" },
  { id: "opt_out", label: "The person opts out" }, { id: "deal", label: "A rep opens a deal" },
];
const FALSE_CLAIM = " We saw you on our pricing page. You would save 40%.";

function Records({ rows, caption }: { rows: RecordRow[]; caption: string }) {
  return (
    <div className="scroll">
      <table>
        <caption>{caption}</caption>
        <thead><tr><th>System</th><th>Record</th><th>What it says</th>{rows.some((r) => r.joined) && <th>Joined by</th>}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.system + r.id}>
              <td>{r.label}</td>
              <td>{r.name}<small>{r.system === "people" ? r.id : [r.id, r.domain].filter(Boolean).join(", ")}</small></td>
              <td>{r.says}</td>
              {r.joined && <td className="joined">{r.joined}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const Then = ({ o }: { o: Outcome }) => <p><b>{outcome(o)}</b> {o.why}</p>;

export function Detail({ m, view, busy, workspace, act, run, show, say }: Props) {
  const [text, setText] = useState(m.draft);
  const [source, setSource] = useState<Draft | null>(null);
  const [faults, setFaults] = useState<string[] | null>(null);
  const [news, setNews] = useState("");
  const q = m.question;
  const feed = view.feeds.find((f) => f.name === q?.feed);

  const check = (value: string) => run(async () => {
    setFaults((await post<{ faults: string[] }>("check", workspace(), { message: m.id, text: value })).faults);
  });
  const write = () => run(async () => {
    const got = await post<Draft>("draft", workspace(), { message: m.id });
    setText(got.text);
    setSource(got);
    setFaults(null);
  });
  const send = () => run(async () => {
    say(null);
    let now = workspace();
    let arrived = "";
    if (news) {
      const got = await post<{ workspace: Workspace; note: string }>("act", now, { action: { do: news, message: m.id } });
      now = got.workspace;
      arrived = `${got.note} `;
    }
    try {
      const got = await post<{ workspace: Workspace; view: View; entry: Sent; again: boolean }>("send", now, { message: m.id, seen: m.seen, text });
      show(got.workspace, got.view);
      say({ kind: "good", text: got.again ? "This message was already sent. Nothing was sent twice." : `${m.id} is in the log as sent to ${got.entry.email}.` });
    } catch (e) {
      if (!(e instanceof Problem)) throw e;
      if (e.view) show(now, e.view);
      if (e.problems.length) setFaults(e.problems);
      throw new Problem(arrived + e.message, e.problems);
    }
  });

  return (
    <>
      <p className={`state ${m.status}`}>{title(m.status)}</p>
      <h2>{m.company}</h2>
      <p className="ask-line">
        {m.agent} wants to send {m.play === "expand" ? "an" : "a"} {PLAY[m.play]} to {m.person || m.email}. Its reason: {m.because || "none given"}.
        {m.play !== m.first_play && <> It began as a {PLAY[m.first_play]}.</>}
      </p>
      {m.status !== "ask" && <p className="reason">{m.why}</p>}

      {m.not_asked.length > 0 && (
        <p className="unasked">Not asked: is {m.company} the same company as {m.not_asked.join(" or ")}? The result is the same either way.</p>
      )}

      {q?.kind === "match" && (
        <div className="question">
          <h3>Is {q.left!.name} the same company as {q.right!.name}?</h3>
          <p>Why it is in doubt: {q.reason}.{m.open_questions > 1 && ` ${m.open_questions} questions are open for this message.`}</p>
          <div className="ways">
            <div><button className="main" disabled={busy} onClick={() => void act({ do: "answer", a: q.a, b: q.b, same: true })}>Same company</button><Then o={q.if_yes} /></div>
            <div><button className="main" disabled={busy} onClick={() => void act({ do: "answer", a: q.a, b: q.b, same: false })}>Two companies</button><Then o={q.if_no} /></div>
          </div>
          <Records rows={q.left!.records} caption={q.left!.name} />
          <Records rows={q.right!.records} caption={q.right!.name} />
        </div>
      )}

      {q?.kind === "feed" && feed && (
        <div className="question">
          <h3>{feed.label} last synced {age(feed.age_hours)} ago. The limit is {age(feed.limit_hours)}.</h3>
          <div className="ways">
            <div><p className="if">If it hides {q.hides}</p><Then o={q.if_yes} /></div>
            <div><p className="if">If it hides nothing</p><Then o={q.if_no} /></div>
          </div>
          <button className="main" disabled={busy} onClick={() => void act({ do: "sync", feed: feed.name })}>{BUTTON.sync(feed.label)}</button>
        </div>
      )}

      {m.better && <p className="act"><button className="main" disabled={busy} onClick={() => void act({ do: "switch", message: m.id, play: m.better })}>{BUTTON.use(m.better)}</button> It fits what billing and usage say.</p>}
      {m.ticket && <p className="act"><button className="main" disabled={busy} onClick={() => void act({ do: "close_ticket", ticket: m.ticket })}>{BUTTON.close(m.ticket)}</button> The message is then decided again.</p>}

      {m.status === "send" && (
        <div className="draft">
          <label htmlFor="text">Message to {m.person}</label>
          <textarea id="text" rows={9} maxLength={4000} value={text} onChange={(e) => { setText(e.target.value); setFaults(null); }} />
          <p className="by"><b>{author(text, source?.text ?? m.draft, source?.by ?? "template")}</b> {source ? source.note : "The template is fixed code filled from the records, no model."}</p>
          {!!source?.refused.length && <ul className="faults">{source.refused.map((f) => <li key={f}>{f}</li>)}</ul>}
          <div className="buttons">
            <button disabled={busy} onClick={() => void write()}>Write with AI</button>
            <button disabled={busy} onClick={() => { const t = text + FALSE_CLAIM; setText(t); void check(t); }}>Add a false claim</button>
            <button disabled={busy} onClick={() => void check(text)}>Check text</button>
            <button disabled={busy || text === m.draft} onClick={() => { setText(m.draft); setFaults(null); setSource(null); }}>Back to template</button>
          </div>
          {faults && (faults.length
            ? <ul className="faults" role="alert">{faults.map((f) => <li key={f}>{f}</li>)}</ul>
            : <p className="fine" role="status">The check found no fault. Read it yourself too: a false sentence in plain words can pass.</p>)}
          <div className="buttons send">
            <label htmlFor="news">Before it leaves</label>
            <select id="news" value={news} onChange={(e) => setNews(e.target.value)}>
              {NEWS.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
            </select>
            <button className="main" disabled={busy} onClick={() => void send()}>Approve and send</button>
          </div>
        </div>
      )}
      {m.status === "sent" && <pre>{m.draft}</pre>}
      {q?.kind !== "match" && m.records.length > 0 && <Records rows={m.records} caption="What the systems say about this company" />}
    </>
  );
}
