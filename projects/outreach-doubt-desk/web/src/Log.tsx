import type { View, Workspace } from "./types";
import { clock, PLAY } from "./view";

export function Log({ ws, view, busy, act }: { ws: Workspace; view: View; busy: boolean; act: (a: object) => Promise<void> }) {
  return (
    <section className="page">
      <h1>Log</h1>
      <h2>Your answers</h2>
      {view.answers.length ? (
        <ul className="plain">
          {view.answers.map((a) => (
            <li key={a.index}>
              {a.a} and {a.b}: {a.same ? "same company" : "two companies"}.{" "}
              <button disabled={busy} onClick={() => void act({ do: "undo", index: a.index })}>Undo</button>
            </li>
          ))}
        </ul>
      ) : <p>No answers yet. An answer covers each later message about the same two companies.</p>}
      <h2>Sent messages</h2>
      {ws.sent.length ? ws.sent.map((s) => (
        <article key={s.message}>
          <p><b>{s.company}</b>, {PLAY[s.play]} {s.message} to {s.email}. {clock(s.at)}.</p>
          <pre>{s.text}</pre>
        </article>
      )) : <p>Nothing was sent yet. Open a message under May go and press Approve and send.</p>}
    </section>
  );
}
