import { useEffect, useState } from "react";
import { call } from "./api";
import type { Act } from "./App";
import type { Home, Thread } from "./types";

function Conversation({ t, act, busy }: { t: Thread; act: Act; busy: boolean }) {
  const [text, setText] = useState(t.proposal?.draft ?? "");
  const [hint, setHint] = useState("");
  const [incoming, setIncoming] = useState("");
  const first = t.client.name.split(" ")[0];

  useEffect(() => {
    setText(t.proposal?.draft ?? "");
    setHint("");
  }, [t.proposal?.draft]);

  return (
    <section className="card">
      <h2>{t.client.name} · {t.client.pet}</h2>
      <div className="chat">
        {t.messages.map((m) => <p key={m.id} className={m.sender}>{m.body}</p>)}
      </div>
      {t.proposal && (
        <div className="draft">
          <small>Assistant read this as: <b>{t.proposal.intent}</b>. Nothing is sent until you press the button.</small>
          <textarea aria-label={`Reply to ${first}`} rows={3} value={text} onChange={(e) => setText(e.target.value)} />
          {hint && <small>{hint}</small>}
          <div className="actions">
            <button disabled={busy || !text.trim()} onClick={() => act(async () => {
              await call(`/api/threads/${t.client.id}/reply`, { body: text });
              return t.proposal?.action ? "Calendar updated and reply sent." : "Reply sent.";
            })}>{t.proposal.button}</button>
            <button className="quiet" disabled={busy} onClick={() => act(async () => {
              const r = await call<{ text: string; note: string }>("/api/reword", { draft: t.proposal!.draft });
              setText(r.text);
              setHint(r.note);
            })}>Make it friendlier (AI)</button>
          </div>
        </div>
      )}
      <form className="actions" onSubmit={(e) => {
        e.preventDefault();
        if (!incoming.trim()) return;
        void act(async () => {
          await call(`/api/threads/${t.client.id}/incoming`, { body: incoming });
          setIncoming("");
        });
      }}>
        <input aria-label={`Text as ${first}`} placeholder={`Type as ${first}: can we do Saturday?`} maxLength={300}
          value={incoming} onChange={(e) => setIncoming(e.target.value)} />
        <button className="quiet" disabled={busy}>Receive</button>
      </form>
    </section>
  );
}

export function Messages({ act, busy, tick }: { home: Home; act: Act; busy: boolean; tick: number }) {
  const [threads, setThreads] = useState<Thread[]>([]);
  useEffect(() => {
    call<Thread[]>("/api/threads").then(setThreads).catch(() => setThreads([]));
  }, [tick]);
  return <>{threads.map((t) => <Conversation key={t.client.id} t={t} act={act} busy={busy} />)}</>;
}
