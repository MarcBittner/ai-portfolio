import Link from "next/link";
import { cookies } from "next/headers";
import { COUNSEL, OWNER, earliestSigning, matrix, seatLabel, seats, view, type Seat } from "@/lib/desk";
import { acknowledgeReceipt, decideItem, deliverDoc, publishDoc, saveItem, sendItem, switchSeat, tryToBreak } from "./actions";

export const dynamic = "force-dynamic";

const day = (d: Date) => d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
const STATUS: Record<string, string> = { drafted: "Draft", in_review: "In review", changes_requested: "Changes requested", approved: "Approved" };

export default async function Page({ searchParams }: { searchParams: Promise<{ doc?: string; said?: string; refused?: string }> }) {
  const query = await searchParams;
  const people = await seats();
  const wanted = (await cookies()).get("seat")?.value;
  const me = people.find((p) => p.id === wanted) ?? people.find((p) => p.id === COUNSEL) ?? people[0];
  const { docs, doc, items, notes, addenda, deliveries } = await view(me.id, query.doc);

  const byId = (id: string) => people.find((p) => p.id === id);
  const cast = [OWNER, COUNSEL, ...people.filter((p) => p.kind === "candidate").map((p) => p.id), "20000000-0000-0000-0000-000000000005"]
    .map(byId).filter((p): p is Seat => Boolean(p));
  const table = doc ? await matrix(doc.id, cast) : null;
  const open = doc?.status === "draft";
  const waiting = items.filter((i) => i.status !== "approved").length;
  const unsent = people.filter((p) => p.kind === "candidate" && !deliveries.some((d) => d.candidate_id === p.id));

  return (
    <>
      <h1>One disclosure document. Each party reads only their own slice.</h1>
      <form action={switchSeat} className="seats" aria-label="Viewing as">
        <span>Viewing as</span>
        {doc && <input type="hidden" name="doc" value={doc.id} />}
        {people.map((p) => (
          <button key={p.id} name="seat" value={p.id} aria-pressed={p.id === me.id}>{seatLabel(p)}</button>
        ))}
      </form>

      {query.said && <p className="said" role="status">{query.said}</p>}
      {query.refused && <p className="refused" role="alert">{query.refused}</p>}

      {!doc ? (
        <p className="card">No document has been sent to you. A draft is invisible to candidates until counsel publishes it and the brand sends it.</p>
      ) : (
        <>
          <div className="tabs">
            {docs.map((d) => (
              <Link key={d.id} href={`/?doc=${d.id}`} aria-current={d.id === doc.id ? "page" : undefined}>
                {d.brand}: {d.title.slice(0, 4)} ({d.status})
              </Link>
            ))}
          </div>
          <h2>{doc.brand}, {doc.title}</h2>
          <p className="muted">
            {open
              ? `${waiting} of ${items.length} items still need counsel approval. Candidates cannot read a draft.`
              : `Published ${doc.published_at ? day(doc.published_at) : ""}. The text is locked for everyone, counsel included.`}
          </p>

          {items.map((item) => (
            <article key={item.id} className="card" id={`item-${item.number}`}>
              <h3>Item {item.number}: {item.title} <span className={`tag ${item.status}`}>{STATUS[item.status]}</span></h3>
              <p>{item.body}</p>
              {notes.filter((n) => n.item_id === item.id).map((n) => (
                <p key={n.id} className={`note ${n.audience}`}>
                  <b>{n.audience === "counsel_only" ? "Counsel only" : "Brand and counsel"}</b> {n.author ? `${n.author}: ` : ""}{n.body}
                </p>
              ))}
              {open && me.kind === "counsel" && item.status === "in_review" && (
                <form action={decideItem}>
                  <input type="hidden" name="item" value={item.id} />
                  <input type="hidden" name="doc" value={doc.id} />
                  <label>Note to the brand<textarea name="note" rows={2} /></label>
                  <div className="row">
                    <button name="verdict" value="approve">Approve</button>
                    <button name="verdict" value="changes" className="quiet">Request changes</button>
                  </div>
                </form>
              )}
              {open && me.kind === "brand" && (
                <>
                  {(item.status === "drafted" || item.status === "changes_requested") && (
                    <form action={sendItem}>
                      <input type="hidden" name="item" value={item.id} />
                      <input type="hidden" name="doc" value={doc.id} />
                      <button>Send to counsel</button>
                    </form>
                  )}
                  <details>
                    <summary>Edit text</summary>
                    <form action={saveItem}>
                      <input type="hidden" name="item" value={item.id} />
                      <input type="hidden" name="doc" value={doc.id} />
                      <label>Item text<textarea name="body" rows={4} defaultValue={item.body} /></label>
                      <button>Save text</button>
                    </form>
                  </details>
                </>
              )}
            </article>
          ))}

          {addenda.map((a) => (
            <article key={a.id} className="card"><h3>{a.state} addendum</h3><p>{a.body}</p></article>
          ))}

          {open && me.kind === "counsel" && (
            <form action={publishDoc}>
              <input type="hidden" name="doc" value={doc.id} />
              <button>Publish and lock</button>
            </form>
          )}

          {!open && (
            <section className="card">
              <h3>Delivery record</h3>
              {deliveries.length === 0 && <p className="muted">Not sent to anyone yet.</p>}
              <div className="scroll">
                <table>
                  <tbody>
                    {deliveries.map((d) => (
                      <tr key={d.id}>
                        <td>{d.candidate ?? me.name}</td>
                        <td>Sent {day(d.delivered_at)}</td>
                        <td>{d.received_at ? `Received ${day(d.received_at)}. Earliest signing date ${day(earliestSigning(d.received_at))}.` : "Receipt not yet acknowledged"}</td>
                        <td>
                          {me.id === d.candidate_id && !d.received_at && (
                            <form action={acknowledgeReceipt}>
                              <input type="hidden" name="delivery" value={d.id} />
                              <input type="hidden" name="doc" value={doc.id} />
                              <button>Acknowledge receipt</button>
                            </form>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {me.kind === "brand" && unsent.length > 0 && (
                <form action={deliverDoc} className="row">
                  <input type="hidden" name="doc" value={doc.id} />
                  <label>Candidate
                    <select name="candidate">{unsent.map((p) => <option key={p.id} value={p.id}>{p.name}, {p.state}</option>)}</select>
                  </label>
                  <button>Send to candidate</button>
                </form>
              )}
            </section>
          )}
        </>
      )}

      {table && (
        <section>
          <h2>Who can read what in this document</h2>
          <p className="muted">Each column is a real query run as that person. Nothing in the page filters the rows.</p>
          <div className="scroll">
            <table className="matrix">
              <thead><tr><th>Row</th>{table.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>
                {table.rows.map((r, i) => (
                  <tr key={i}>
                    <th>{r.label}</th>
                    {r.cells.map((yes, j) => <td key={j} className={yes ? "yes" : "no"}>{yes ? "Reads" : "Hidden"}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <form action={tryToBreak}>
        {doc && <input type="hidden" name="doc" value={doc.id} />}
        <button className="quiet">Try to read and approve as this person</button>
      </form>
    </>
  );
}
