import { useEffect, useState } from "react";
import { call } from "./api";
import type { Picked } from "./App";
import type { Files, Ticket } from "./types";

export function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function TicketPanel({ files, picked, onOpen }: { files: Files; picked: Picked; onOpen: (t: Ticket) => void }) {
  const [ticket, setTicket] = useState<Ticket>();
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  useEffect(() => {
    let live = true;
    call<Ticket>("/api/ticket", { files, person: picked.person, doc: picked.doc }).then(
      (t) => { if (live) setTicket(t); }, (e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [files, picked.person, picked.doc]);

  if (error) return <p role="alert">{error}</p>;
  if (!ticket) return <section className="panel"><p>Cutting the exports down to the rows that still give the wrong answer. This can take up to 15 seconds…</p></section>;
  return (
    <section className="panel ticket">
      <h2>Ticket</h2>
      <p>Repair sits with: <b>{ticket.owner}</b></p>
      <p><b>{ticket.rows_before} rows cut down to {ticket.rows_after}.</b> They were loaded again and give the same wrong answer. The firm's names are replaced.</p>
      <p className={`source ${ticket.source}`}>
        {ticket.source === "model"
          ? <>Summary worded by a language model ({ticket.label}). Code checked it: {ticket.checked}</>
          : <>Summary written by rules, not by a model. {ticket.checked}</>}
      </p>
      <pre tabIndex={0}>{ticket.body}</pre>
      <div className="row">
        <button onClick={() => navigator.clipboard.writeText(ticket.body).then(() => setCopied("Copied"), () => setCopied("The browser refused. Select the text instead."))}>Copy ticket</button>
        <button className="quiet" onClick={() => save("reproduction.json", JSON.stringify({ files: ticket.files }, null, 2))}>Download reproduction</button>
        <button className="quiet" onClick={() => onOpen(ticket)}>Open the reproduction here</button>
        <span role="status">{copied}</span>
      </div>
      <details>
        <summary>Key for your team, not part of the ticket</summary>
        <div className="scroll">
          <table className="rows"><tbody>
            {ticket.key.map((k) => <tr key={k.ticket}><th scope="row">{k.ticket}</th><td><code>{k.firm}</code></td></tr>)}
          </tbody></table>
        </div>
      </details>
    </section>
  );
}
