import { CopyText } from "./CallView";
import type { Review, Settings } from "./types";

const RESULT = { fixed: "Fixed", same: "Still fails", worse: "New fault", theirs: "Not ours" };

export function Change({ form, setForm, review, stale, busy, error, onReplay, onOpen }: {
  form: Settings; setForm: (s: Settings) => void; review: Review | null; stale: boolean; busy: boolean; error: string;
  onReplay: () => void; onOpen: (id: string) => void;
}) {
  const set = <K extends keyof Settings>(key: K, value: Settings[K]) => setForm({ ...form, [key]: value });
  const number = (key: "sbc_rtp_low" | "sbc_rtp_high" | "fw_rtp_low" | "fw_rtp_high" | "udp_flood_pps" | "peak_calls", label?: string) => (
    <input type="number" required aria-label={label} value={Number.isNaN(form[key]) ? "" : form[key]} min={1} max={1_000_000}
      onChange={(e) => set(key, e.target.valueAsNumber)} />
  );
  return (
    <section className="change" id="change">
      <h2>Try the change before you make it</h2>
      <p>The form starts with the settings of today. Change one and the six calls are simulated again from the first packet, then judged by the same rules.</p>
      <form onSubmit={(e) => { e.preventDefault(); onReplay(); }}>
        <div className="fields">
          <label><b>Carrier addresses that may reach SIP</b><small>Firewall. The carrier publishes 198.51.100.16/28</small>
            <input type="text" value={form.fw_sip_sources} maxLength={400} onChange={(e) => set("fw_sip_sources", e.target.value)} /></label>
          <label><b>Contact address on the Lakeside trunk</b><small>SBC</small>
            <select value={form.sbc_contact} onChange={(e) => set("sbc_contact", e.target.value as Settings["sbc_contact"])}>
              <option value="private">private, 10.20.0.5</option><option value="public">public, 203.0.113.10</option></select></label>
          <div className="range"><b>Audio ports the SBC uses</b><small>SBC</small>
            <span>{number("sbc_rtp_low", "SBC audio ports, from")} to {number("sbc_rtp_high", "SBC audio ports, to")}</span></div>
          <div className="range"><b>Audio ports the firewall lets in</b><small>Firewall</small>
            <span>{number("fw_rtp_low", "Firewall audio ports, from")} to {number("fw_rtp_high", "Firewall audio ports, to")}</span></div>
          <label><b>UDP flood limit for one source</b><small>Firewall, packets a second. One call needs 50</small>{number("udp_flood_pps")}</label>
          <label><b>If the member lookup fails, go to</b><small>Contact flow</small>
            <select value={form.flow_on_error} onChange={(e) => set("flow_on_error", e.target.value as Settings["flow_on_error"])}>
              <option value="disconnect">Disconnect</option><option value="queue">Member services queue</option></select></label>
          <label><b>Calls at once at the busiest hour</b><small>Your forecast, not a setting</small>{number("peak_calls")}</label>
        </div>
        <p className="buttons"><button className="main" type="submit" disabled={busy}>{busy ? "Replaying…" : "Replay all six calls"}</button>
          {stale && <span className="quiet">You changed the form. Replay to see the result.</span>}</p>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {review && (
        <div className={`review ${review.state} ${stale ? "stale" : ""}`} aria-live="polite">
          <h3>{review.headline}</h3>
          {review.stops.length > 0 && <ul>{review.stops.map((s) => <li key={s}>{s}</li>)}</ul>}
          {review.rest.length > 0 && <p>{review.rest.join(" ")}</p>}
          <div className="scroll">
            <table className="outcome">
              <thead><tr><th>Ticket</th><th>Today</th>{review.state !== "none" && <><th>With your change</th><th>Result</th></>}</tr></thead>
              <tbody>{review.tickets.map((t) => (
                <tr key={t.id}>
                  <td>{review.state === "none" ? t.title : <button type="button" className="link" onClick={() => onOpen(t.id)}>{t.title}</button>}</td>
                  <td data-label="Today">{t.before.title}</td>{review.state !== "none" && <><td data-label="With your change">{t.after.title}</td><td><span className={`result ${t.result}`}>{RESULT[t.result]}</span></td></>}
                </tr>))}</tbody>
            </table>
          </div>
          <h3>What six calls cannot show</h3>
          <div className="scroll">
            <table className="checks"><tbody>{review.risks.map((r) => (
              <tr key={r.id}><td className={`dot ${r.ok ? "ok" : "bad"}`}>{r.ok ? "OK" : r.blocks ? "Stops it" : "Open today"}</td><td>{r.name}</td><td>{r.text}</td></tr>))}
            </tbody></table>
          </div>
          {review.state !== "none" && !stale && <CopyText label="Change request with rollback" text={review.text} />}
        </div>
      )}
    </section>
  );
}
