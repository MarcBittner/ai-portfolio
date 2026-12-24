import { useEffect, useState } from "react";
import { call } from "./api";
import { RequestForm } from "./RequestForm";
import type { Apply, Cited, Fact, Plan, Ticket, Workspace } from "./types";
import { editRequest, KIND_NAMES, money, num, removeRequest, short, STATUS_NAMES, ticketText } from "./view";

interface Props { ws: Workspace; plan: Plan; apply: Apply; selected: string; select: (id: string) => void }

const ENGINES: [string, string][] = [["ai_overview", "AI Overviews"], ["chatgpt", "ChatGPT"], ["perplexity", "Perplexity"], ["gemini", "Gemini"]];
const CITED: Record<Cited, string> = { us: "cites us", others: "others", none: "–" };

function Count({ asked, fact }: { asked: number; fact: Fact }) {
  const steps = [{ label: "Promised", clicks: asked, note: "the number in the request" }, ...fact.steps];
  const top = Math.max(1, ...steps.map((s) => s.clicks));
  return (
    <ol className="count">
      {steps.map((s, i) => (
        <li key={s.label} title={s.note}>
          <span>{s.label}<small>{s.note}</small></span>
          <i className={i === steps.length - 1 ? "last" : i === 0 ? "first" : ""} style={{ width: `${Math.max(0.5, (Math.max(0, s.clicks) / top) * 100)}%` }} />
          <b>{num(s.clicks)}</b>
        </li>
      ))}
    </ol>
  );
}

export function Detail({ ws, plan, apply, selected, select }: Props) {
  const item = plan.items.find((i) => i.id === selected || i.members.includes(selected));
  const request = ws.requests.find((r) => r.id === selected) ?? (item?.members.length === 1 ? ws.requests.find((r) => r.id === item.members[0]) : undefined);
  const [wording, setWording] = useState(request?.wording ?? "");
  const [ticket, setTicket] = useState<Ticket>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [editing, setEditing] = useState(false);

  // A ticket quotes the plan it was written from, so a new plan makes it out of date.
  useEffect(() => { setTicket(undefined); setCopied(false); }, [plan]);

  async function write() {
    setBusy(true);
    setError("");
    try {
      setTicket(await call<Ticket>("/api/ticket", { workspace: ws, id: selected }));
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(ticketText(ticket!));
      setCopied(true);
    } catch {
      setError("Copy was refused. Select the text instead.");
    }
  }
  const writeButton = item?.status === "do" && (
    <button disabled={busy} onClick={() => void write()}>{busy ? "Writing…" : item.members.length > 1 ? "Write the shared ticket" : "Write the ticket"}</button>
  );
  const written = <>
    {error && <p className="error" role="alert">{error}</p>}
    {ticket && (
      <div className="ticket">
        <p className={`by ${ticket.by}`}><b>{ticket.by === "model" ? "Language model" : "Fixed rules"}.</b> {ticket.note}</p>
        <pre>{ticketText(ticket)}</pre>
        <button className="plain" onClick={() => void copy()}>{copied ? "Copied" : "Copy ticket"}</button>
      </div>
    )}
  </>;

  if (!item) return <section className="card"><h2>Pick a request</h2><p>Press a title in the list to see how its number was reached.</p></section>;
  if (!request) {
    return (
      <section className="card">
        <span className={`pill ${item.status}`}>{STATUS_NAMES[item.status]}</span>
        <h2>{item.title}</h2>
        <p>None of these is worth a ticket, a check and a release of its own. Sent together they share one.</p>
        <ul>{item.members.map((m) => (
          <li key={m}><button className="link" onClick={() => select(m)}>{m} {ws.requests.find((r) => r.id === m)?.title}</button> {num(plan.facts[m].clicks)} clicks</li>
        ))}</ul>
        <p>{item.reason}</p>
        <div className="row">{writeButton}</div>
        {written}
      </section>
    );
  }
  const fact = plan.facts[request.id];
  const engines = ENGINES.filter(([k]) => fact.cited[k]?.[1]);
  const onePage = new Set(fact.evidence.map((e) => e.page)).size === 1;
  const canForce = item.status !== "blocked" && !item.reason.startsWith("Waits for");


  return (
    <section className="card">
      <span className={`pill ${item.status}`}>{STATUS_NAMES[item.status]}</span>
      <h2>{request.title}</h2>
      <p className="sub">{request.id} · {KIND_NAMES[request.kind]}{request.asked_by && ` · asked by ${request.asked_by}`}
        {item.members.length > 1 && <> · part of <button className="link" onClick={() => select(item.id)}>{item.id}</button></>}</p>
      <p className="reason">{item.reason}</p>
      {item.pinned && item.cost !== null && (
        <p className="price"><b>Forcing this costs {money(item.cost)} a month.</b>{" "}
          {item.displaces.length ? <>It pushes out {item.displaces.map((d) => d.title).join("; ")}.</> : "It pushes nothing out."}</p>
      )}
      <div className="row">
        {canForce && (request.pinned || item.status !== "do") && (request.pinned
          ? <button className="plain" onClick={() => void apply((w) => editRequest(w, request.id, { pinned: false }))}>Let the ranking decide</button>
          : <button className="plain" onClick={() => void apply((w) => editRequest(w, request.id, { pinned: true }))}>Force into this month</button>)}
        {fact.existing && (
          <button onClick={() => void apply((w) => editRequest(w, request.id, {
            kind: "refresh", pages: [fact.existing!], title: `Refresh ${short(fact.existing!)} instead of a new page`, queries: [], searches: 0,
          }))}>Refresh the existing page instead</button>
        )}
        {writeButton}
      </div>
      {written}

      {fact.steps.length > 0 && <><h3>Clicks a month, step by step</h3><Count asked={request.asked_clicks ?? 0} fact={fact} /></>}
      {fact.views > 0 && <p>Plus {num(fact.views)} views a month of AI Overviews that would cite us. ChatGPT, Perplexity and Gemini have no view counts in the export, so they are shown below but not counted.</p>}

      <h3>Wording and claims risk</h3>
      <form onSubmit={(e) => { e.preventDefault(); void apply((w) => editRequest(w, request.id, { wording })); }}>
        <textarea aria-label="Proposed wording" rows={2} maxLength={2000} value={wording} onChange={(e) => setWording(e.target.value)} />
        <div className="row">
          <button className="plain" disabled={wording === (request.wording ?? "")}>Check wording</button>
          <span className={`claim ${request.wording?.trim() ? fact.claims.level : ""}`}>{!request.wording?.trim() ? "No wording to check yet" : { clear: "Clear to write", review: "Needs the claims team: 2 hours", stop: "Cannot go out" }[fact.claims.level]}</span>
        </div>
      </form>
      {fact.claims.findings.length > 0 && <ul className="findings">{fact.claims.findings.map((f) => (
        <li key={f.phrase + f.level}><b>“{f.phrase}”</b> {f.why}</li>
      ))}</ul>}

      {fact.evidence.length > 0 && (
        <>
          <h3>Searches behind it</h3>
          <p className="sub">{num(fact.brand_views)} of {num(fact.all_views)} views are branded.{" "}
            {engines.length === 0 ? "The export shows no AI answers for these searches." : <>AI answers that cite us: {engines
              .map(([k, n]) => `${n} ${fact.cited[k][0]} of ${fact.cited[k][1]}`).join(", ")}.</>}</p>
          <div className="scroll">
            <table className="searches">
              <thead><tr><th>Search</th><th className="n">Views</th><th className="n">Clicks</th><th className="n">Position</th>{engines.map(([k, n]) => <th key={k}>{n}</th>)}</tr></thead>
              <tbody>{fact.evidence.map((e) => (
                <tr key={e.query + e.page} className={e.brand ? "brand" : ""}>
                  <td>{e.query}<small>{[!onePage && short(e.page), e.brand && "branded"].filter(Boolean).join(", ")}</small></td><td className="n">{num(e.views)}</td>
                  <td className="n">{num(e.clicks)}</td><td className="n">{e.position}</td>
                  {engines.map(([k]) => <td key={k} className={`cited ${e.engines[k]}`}>{CITED[e.engines[k]]}</td>)}
                </tr>
              ))}</tbody>
            </table>
          </div>
        </>
      )}
      <div className="row">
        <button className="link" onClick={() => setEditing(!editing)}>{editing ? "Close the form" : "Edit this request"}</button>
        <button className="link" onClick={() => void apply((w) => removeRequest(w, request.id))}>Take it off the list</button>
      </div>
      {editing && <RequestForm key={JSON.stringify(request)} ws={ws} start={request} action="Rank again" cancel={() => setEditing(false)}
        save={async (r) => {
          const ok = await apply((w) => ({ ...w, requests: w.requests.map((x) => (x.id === r.id ? r : x)) }));
          if (ok) { setWording(r.wording ?? ""); setEditing(false); }
          return ok;
        }} />}
    </section>
  );
}
