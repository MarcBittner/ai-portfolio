import type { Config, Files, Proof, Run } from "./api";
import { plural, readingWords } from "./view";

type Props = {
  proof: Proof; files: Files; config: Config; runs: { today?: Run; after?: Run }; busy: boolean;
  run: (which: "today" | "after", c: Config) => void; accept: (p: NonNullable<Run["proposal"]>) => void;
};

export function Today({ proof, files, config, runs, busy, run, accept }: Props) {
  const n = proof.questions.length > 0 ? 4 : 3;
  const { today, after } = runs;
  return (
    <section id="today">
      <h2>{n}. Today's orders</h2>
      {proof.verdict === "stop" ? <p className="held">Nothing is sent while the verdict is red.</p> : !files.today.trim() ? <p>Add today's export under "Your own files" to try the connector on it.</p> : (
        <>
          <p>The export goes back a few days, so orders that were made by hand stand in it too. The printer here is a stand-in: sending an order puts it on the list below.</p>
          <button className="main" disabled={busy || !!(today && !today.stop)} onClick={() => run("today", config)}>{today && !today.stop ? "Sent" : "Send today's orders"}</button>
          {today && <Result r={today} />}
          {files.after && today && !today.stop && (
            <div className="next">
              <h3>The next morning</h3>
              <p>The pharmacy's order system was updated overnight. The export has the same columns as before.</p>
              <button className="main" disabled={busy || !!after} onClick={() => run("after", config)}>Send the export after the update</button>
              {after && <Result r={after} accept={accept} busy={busy} />}
            </div>)}
        </>)}
    </section>);
}

function Result({ r, accept, busy }: { r: Run; accept?: Props["accept"]; busy?: boolean }) {
  if (r.stop) {
    return (
      <div className="stopped" role="status">
        <h3>Stopped. Nothing was printed.</h3>
        <p>{r.stop.replace(" Nothing was printed.", "")}</p>
        {r.known_changed.length > 0 && (
          <div className="scroll"><table>
            <thead><tr><th>Order</th><th>Was made as</th><th>Now reads as</th></tr></thead>
            <tbody>{r.known_changed.map((k) => <tr key={k.rx}><td><b>{k.rx}</b><small>{k.drug}</small></td><td>{k.made}</td><td className="bad">{k.reads}</td></tr>)}</tbody>
          </table></div>)}
        {r.proposal && accept && (
          <>
            <p><b>New reading that fits:</b> {readingWords(r.proposal.reading)}. It explains {r.proposal.fits} of the {r.proposal.of} orders already made. The old one explains {r.proposal.fits_now}.</p>
            <button className="main" disabled={busy} onClick={() => accept(r.proposal!)}>Accept the new reading and send again</button>
          </>)}
      </div>);
  }
  return (
    <div className="result" role="status">
      <p><b>{r.print.length} sent, {r.held.length} held, {r.skipped.length} skipped because they were already made.</b> {plural(r.known_read, "known order")} in the file still {r.known_read === 1 ? "reads" : "read"} by the same rules.</p>
      <div className="two">
        <div>
          <h3>Sent to the printer</h3>
          <ul>{r.print.map((p) => <li key={p.rx}><b>{p.rx}</b> {p.job.tablets} x {p.job.label_strength} {p.job.ingredient}
            {p.job.powder !== p.job.ingredient && <small>{+p.job.powder_mg_per_tablet.toPrecision(4)} mg {p.job.powder} in each</small>}</li>)}
            {!r.print.length && <li>None.</li>}</ul>
        </div>
        <div>
          <h3>Held for a person</h3>
          <ul>{r.held.map((h, i) => <li key={h.rx + i}><b>{h.rx || "No number"}</b> {h.drug}<small>{h.why}</small></li>)}{!r.held.length && <li>None.</li>}</ul>
        </div>
      </div>
    </div>);
}
