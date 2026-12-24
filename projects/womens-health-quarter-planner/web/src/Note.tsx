import { useEffect, useState } from "react";
import { reasonsFor } from "./model/advise";
import type { Outcome } from "./model/plan";
import { moveText, num, reasonText, waiting, weekOf } from "./model/words";
import type { Move, Quarter } from "./model/types";

type Answer = { text: string; source: "model" | "rules"; why: string };

export function noteFacts(q: Quarter, moves: Move[], now: Outcome) {
  const valid = moves.filter((m) => !now.refused.some((r) => r.move === m));
  return {
    bottleneck: waiting(now).find(([on]) => on !== "shared work")?.[0] ?? "",
    decisions: reasonsFor(q, valid).map((r) => ({
      kind: r.move.kind, names: "launch" in r.move ? [r.move.launch] : r.move.kind === "agents" ? [r.move.team] : [r.move.from, r.move.to],
      text: moveText(q, r.move), reason: reasonText(q, r),
    })),
    ships: now.rows.filter((r) => r.inQuarter).map((r) => r.id),
    misses: now.rows.filter((r) => !r.inQuarter && !r.stopped).map((r) => ({ name: r.id, why: r.why })),
  };
}

export function Note({ q, moves, before, now }: { q: Quarter; moves: Move[]; before: Outcome; now: Outcome }) {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [state, setState] = useState<"" | "busy" | "failed">("");
  const facts = JSON.stringify(noteFacts(q, moves, now));
  // A note about an older plan must not stay on screen.
  useEffect(() => { setAnswer(null); setState(""); }, [facts]);
  useEffect(() => {
    if (state !== "busy") return;
    const stop = new AbortController();
    fetch("/api/note", { method: "POST", headers: { "content-type": "application/json" }, body: facts, signal: stop.signal })
      .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((a: Answer) => { setAnswer(a); setState(""); })
      .catch(() => { if (!stop.signal.aborted) setState("failed"); });
    return () => stop.abort();
  }, [state, facts]);
  return (
    <section className="card">
      <h2>Tell the partner teams</h2>
      <p className="row"><button className="primary" disabled={state === "busy"} onClick={() => setState("busy")}>{state === "busy" ? "Writing, up to 20 seconds" : "Write the decision note"}</button>
        <span className="quiet">A text for Product, Science, Clinical and Regulatory. It is not sent to them.</span></p>
      {state === "failed" && <p className="said no" role="alert">The server did not answer. Your plan is safe in this browser. Press the button again.</p>}
      {answer && (
        <article className="note" aria-live="polite">
          <p className="quiet"><b>{answer.source === "model" ? "Written by the language model, checked by code." : "Written by fixed rules, not by a model."}</b> {answer.why}</p>
          <p>{answer.text}</p>
          <p className="quiet">The dates below come from the planner, not from the model.</p>
          <ul>
            {now.rows.map((r) => <li key={r.id}>{r.id}: {r.stopped ? "stopped" : `${weekOf(r.finish)}${r.inQuarter ? "" : ", after the quarter"}`}</li>)}
            <li>Members helped a month: {num(now.helped)}. With no change: {num(before.helped)}.</li>
          </ul>
        </article>
      )}
    </section>
  );
}
