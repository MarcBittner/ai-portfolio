import { useEffect, useState } from "react";
import type { Row, View } from "../shared/types.js";

const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;

function headline(v: View): [string, string] {
  const c = v.counts;
  if (v.phase === "unconfirmed") {
    return ["The provider timed out. Who got the text?",
      "Sending again blind could text people twice, and the list has changed again while we waited."];
  }
  if (v.phase === "done") {
    return [`${c.delivered} members texted once each. ${c.secondTexts} second texts.`,
      "The retry asked the provider what it already had, rechecked the rest, and sent only those."];
  }
  if (v.checked) {
    return [`${c.wrongIfSentAsListed} of ${c.listed} texts would be wrong if sent as listed`,
      `${c.send} may be sent now, ${c.hold} are held. Amounts come from the balance as it is now.`];
  }
  return [`${c.listed} repayment texts are about to go out from a ${v.listedAt} list`,
    `It is ${v.now} ET. Since the list was built, members have repaid and replied STOP. Who may still be texted?`];
}

function status(r: Row): [string, string] {
  if (r.delivery === "unknown") return ["Unknown", "warn"];
  if (r.delivery === "delivered") return ["Delivered", "ok"];
  if (!r.verdict) return ["Queued", ""];
  return r.verdict.send ? ["Send", "ok"] : ["Held", "stop"];
}

export function App() {
  const [view, setView] = useState<View>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function call(path: string, method = "POST") {
    setBusy(true);
    setError("");
    try {
      const res = await fetch(path, { method });
      const body = await res.json();
      // Errors carry the current state: another visitor may have moved the campaign on.
      setView(res.ok ? body : body.view);
      if (!res.ok && res.status !== 424) setError(body.error);
    } catch {
      setError("The server could not be reached. Try again.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => { void call("/api/campaign", "GET"); }, []);

  if (!view) return <main><p>{error || "Loading..."}</p></main>;
  const [title, lead] = headline(view);

  return (
    <main>
      <header>
        <span>Lifecycle SMS · Repayment reminder, due Mon Dec 14 · invented data</span>
        <button className="quiet" disabled={busy} onClick={() => call("/api/reset")}>Reset sample data</button>
      </header>

      <h1>{title}</h1>
      <p className="lead">{lead}</p>

      <div className="actions">
        {view.phase === "queued" && !view.checked &&
          <button disabled={busy} onClick={() => call("/api/recheck")}>Recheck against live data</button>}
        {view.phase === "queued" && view.checked && <>
          <button disabled={busy} onClick={() => call("/api/send")}>Send {view.counts.send} texts</button>
          <button className="quiet" disabled={busy} onClick={() => call("/api/draft")}>Draft wording with AI</button>
        </>}
        {view.phase === "unconfirmed" &&
          <button disabled={busy} onClick={() => call("/api/retry")}>Retry safely</button>}
      </div>
      <p aria-live="polite" className={view.phase === "unconfirmed" ? "note warn" : "note"}>{view.message}</p>
      {error && <p role="alert" className="note stop">{error}</p>}

      {view.blindResend && (
        <p className="note stop">
          <b>Resending the same list blind would have</b> texted {view.blindResend.secondTexts} members a second time
          ({view.blindResend.alreadyRepaid} of them already repaid) and texted {view.blindResend.toOptedOut} who has since replied STOP.
        </p>
      )}

      <section className="sms">
        <h2>The text</h2>
        <blockquote>{view.copy.preview}</blockquote>
        <p><span className="tag">{view.copy.source === "model" ? "Written by AI model" : "Rule-based"}</span> {view.copy.label}. {view.copy.checked}</p>
      </section>

      <h2>Changes since the {view.listedAt} list</h2>
      <ul className="events">
        {view.events.map((e) => <li key={e.at + e.id}><time>{e.at} ET</time> <b>{e.id}</b> {e.what}</li>)}
      </ul>

      <h2>Recipients</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Member</th><th>Status</th><th>Why</th><th>Listed</th><th>Now</th><th>Their time</th><th>Phone</th></tr></thead>
          <tbody>
            {view.rows.map((r) => {
              const [label, tone] = status(r);
              const amount = r.verdict?.amountCents;
              return (
                <tr key={r.id}>
                  <td><b>{r.id}</b></td>
                  <td><span className={`tag ${tone}`}>{label}</span></td>
                  <td className="why">{r.note || (r.verdict ? r.verdict.detail : "Not rechecked")}</td>
                  <td>{dollars(r.listedCents)}</td>
                  <td className={amount !== undefined && amount !== r.listedCents ? "changed" : ""}>{amount === undefined ? "?" : dollars(amount)}</td>
                  <td>{r.localTime}<br /><small>{r.city}</small></td>
                  <td>{r.phone}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <h2>Send-time rules</h2>
      <p>Hold a member who replied STOP on that phone, has repaid, shares a phone with another profile in the send,
        has had 3 texts in 7 days, or is outside 8 AM to 9 PM their time.</p>

      <h2>Counters</h2>
      <dl>
        {Object.entries(view.metrics).map(([name, value]) => <div key={name}><dt>{name.replaceAll("_", " ")}</dt><dd>{value}</dd></div>)}
      </dl>
      <p><a href="/metrics">/metrics</a> serves the same numbers as plain text.</p>
    </main>
  );
}
