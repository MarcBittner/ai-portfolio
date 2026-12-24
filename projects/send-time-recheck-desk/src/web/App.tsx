import { useEffect, useState } from "react";
import type { Row, View } from "../shared/types.js";

/** One id per browser tab, so visitors do not share a campaign. A reload keeps it. */
function visitorId(): string {
  const fresh = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
  try {
    const id = sessionStorage.getItem("visitor") ?? fresh;
    sessionStorage.setItem("visitor", id);
    return id;
  } catch {
    return fresh; // Storage is blocked: the id lasts until the page is reloaded.
  }
}
const VISITOR = visitorId();

const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;

function headline(v: View): [string, string] {
  const c = v.counts;
  if (v.phase === "unconfirmed") {
    return ["The provider timed out. Who got the text?",
      "Sending the list again could text people twice. Two more members have also changed while we waited."];
  }
  if (v.phase === "done") {
    return [`${c.accepted} members texted once, ${c.secondTexts} texted twice`,
      "The retry asked the provider which texts it already had, rechecked the other members, and sent only what was still right."];
  }
  if (v.checked) {
    return [`${c.wrongIfSentAsListed} of ${c.listed} texts would be wrong if sent as listed`,
      `${c.hold} members should not be texted now. ${c.amountCorrected} more would have been sent an old amount. ${c.send} texts are ready to send.`];
  }
  return [`${c.listed} repayment texts are about to go out from a ${v.listedAt} list`,
    `It is ${v.now} ET. Since the list was built, members have repaid or replied STOP. Which of these texts are still right?`];
}

function status(r: Row): [string, string] {
  if (r.delivery === "unknown") return ["Unknown", "warn"];
  if (r.delivery === "accepted") return ["Accepted", "ok"];
  if (!r.verdict) return ["Queued", ""];
  return r.verdict.send ? ["Ready", "ok"] : ["Held", "stop"];
}

export function App() {
  const [view, setView] = useState<View>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function call(path: string, method = "POST") {
    setBusy(path);
    setError("");
    try {
      const res = await fetch(path, { method, headers: { "x-visitor": VISITOR }, signal: AbortSignal.timeout(30_000) });
      const body = await res.json();
      // Errors carry the current state: another tab or a restart may have moved the campaign.
      const next = res.ok ? body : body.view;
      if (next) setView(next);
      if (!res.ok && res.status !== 424) setError(body.error);
    } catch {
      setError("The server did not answer. Press the button again.");
    } finally {
      setBusy("");
    }
  }
  const load = () => call("/api/campaign", "GET");

  useEffect(() => { void load(); }, []);

  if (!view) {
    return (
      <main>
        <h1>Send-time recheck</h1>
        {error ? <><p role="alert" className="note stop">{error}</p><button onClick={load}>Load the campaign</button></> : <p>Loading the campaign…</p>}
      </main>
    );
  }
  const [title, lead] = headline(view);
  const off = busy !== "";

  return (
    <main>
      <header>
        <p><b>Send-time recheck</b> for teams that send lifecycle texts. It checks each member again just before the text goes out,
          and recovers from a provider timeout without texting anyone twice. Demo with invented data.</p>
        <button className="quiet" disabled={off} onClick={() => call("/api/reset")}>Reset sample data</button>
      </header>

      <h1>{title}</h1>
      <p className="lead">{lead}</p>

      <div className="actions">
        {view.phase === "queued" && !view.checked &&
          <button disabled={off} onClick={() => call("/api/recheck")}>Recheck against live data</button>}
        {view.phase === "queued" && view.checked && <>
          <button disabled={off} onClick={() => call("/api/send")}>Send {view.counts.send} texts</button>
          <button className="quiet" disabled={off} onClick={() => call("/api/draft")}>Draft wording with AI</button>
        </>}
        {view.phase === "unconfirmed" &&
          <button disabled={off} onClick={() => call("/api/retry")}>Retry safely</button>}
      </div>
      <p aria-live="polite" className={view.phase === "unconfirmed" ? "note warn" : "note"}>
        {busy === "/api/draft" ? "Asking the AI model. This can take up to 20 seconds." : view.message}
      </p>
      {error && <p role="alert" className="note stop">{error}</p>}

      {view.phase === "done" && view.blindResend && (
        <p className="note stop">
          <b>Sending all {view.blindResend.texts} again without a check</b> would have texted {view.blindResend.secondTexts} members a second time
          ({view.blindResend.alreadyRepaid} of them has repaid since) and {view.blindResend.toOptedOut} member who had just replied STOP.
        </p>
      )}

      <h2>Changes since the {view.listedAt} list</h2>
      <ul className="events">
        {view.events.map((e) => <li key={e.at + e.id}><time>{e.at} ET</time><span><b>{e.id}</b> {e.what}</span></li>)}
      </ul>

      <h2>The text, as {view.copy.previewFor} gets it</h2>
      <blockquote>{view.copy.preview}</blockquote>
      <p><span className="tag">{view.copy.source === "model" ? "Written by AI" : "Standard wording"}</span> {view.copy.label && `${view.copy.label}. `}{view.copy.checked}</p>

      <h2>Members on the list</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Member</th><th>Status</th><th>Why</th><th>Owed at {view.listedAt}</th><th>Owes now</th><th>Earlier texts, 7 days</th><th>Their time</th><th>Phone</th></tr></thead>
          <tbody>
            {view.rows.map((r) => {
              const [label, tone] = status(r);
              return (
                <tr key={r.id}>
                  <td><b>{r.id}</b></td>
                  <td><span className={`tag ${tone}`}>{label}</span></td>
                  <td className="why">{r.why}</td>
                  <td data-label={`Owed at ${view.listedAt}`}>{dollars(r.listedCents)}</td>
                  <td data-label="Owes now"><span className={r.nowCents !== null && r.nowCents !== r.listedCents ? "changed" : ""}>
                    {r.nowCents === null ? "?" : dollars(r.nowCents)}</span></td>
                  <td data-label="Earlier texts, 7 days">{r.textsThisWeek}</td>
                  <td data-label="Their time">{r.localTime} <small>{r.city}</small></td>
                  <td data-label="Phone">{r.phone}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <h2>When a text is held</h2>
      <ul>
        <li>Someone replied STOP from that phone.</li>
        <li>The member has repaid.</li>
        <li>Another member with the same phone already gets this text.</li>
        <li>The member had 3 or more texts in the last 7 days.</li>
        <li>It is earlier than 8 AM or later than 8:59 PM where the member lives.</li>
      </ul>

      <h2>Counters for this run</h2>
      <dl>
        {Object.entries(view.metrics).map(([name, value]) => <div key={name}><dt>{name.replaceAll("_", " ")}</dt><dd>{value}</dd></div>)}
      </dl>
      <p><a href="/metrics">Open /metrics</a> for the totals of all visitors since the server started, as plain text.</p>

      <h2>What is real here</h2>
      <p>The checks, the message keys and the recovery run on the server. The members, the clock and the text provider are invented,
        and no real text is sent. The provider loses its answer to the first send on purpose, after taking 4 texts.</p>
    </main>
  );
}
