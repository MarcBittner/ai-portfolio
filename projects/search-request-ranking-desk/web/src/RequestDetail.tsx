import { useState } from "react";
import type { Update } from "./App";
import { acceptModelWording, checkClaims, saferWording, type Level } from "./engine/claims";
import { changesWording, HORIZON_WEEKS, isProductPage, KINDS, num, pct, usd, visitWorth } from "./engine/forecast";
import { handover } from "./engine/handover";
import type { Entry, Member, YesCost } from "./engine/plan";
import type { Desk, WorkRequest } from "./engine/types";
import { RequestForm } from "./RequestForm";
import type { State } from "./store";
import { Copy } from "./ui";

const LEVEL: Record<Level, string> = { clear: "Clear", disclaimer: "Allowed with disclaimer", review: "Medical review, one extra content day", stop: "Held" };

export function RequestDetail({ entry, state, update, cost }: { entry: Entry; state: State; update: Update; cost?: YesCost }) {
  const text = handover(entry, state.desk);
  const [show, setShow] = useState(false);
  const pin = (on: boolean) => update(`${on ? "Do it anyway" : "Back to its own rank"}: "${entry.title}"`, (s) => edit(s, entry.members.map((m) => m.request.id), (r) => ({ ...r, pinned: on })));
  return (
    <div className="detail">
      {entry.members.map((m) => <One key={m.request.id} m={m} desk={state.desk} update={update} many={entry.members.length > 1} />)}
      <div className="tools">
        {entry.status !== "held" && (entry.pinned
          ? <button onClick={() => pin(false)}>Give it its own rank back</button>
          : entry.status !== "now" && <button disabled={!cost?.fits} onClick={() => pin(true)}>Do it anyway{cost?.fits ? `, for ${usd(cost.lost)}` : ": not enough days"}</button>)}
        <button onClick={() => setShow(!show)} aria-expanded={show}>Handover for the team</button>
      </div>
      {show && <div><Copy text={text} label="Copy handover" /><pre>{text}</pre></div>}
    </div>
  );
}

const edit = (s: State, ids: string[], f: (r: WorkRequest) => WorkRequest): State => ({ ...s, desk: { ...s.desk, requests: s.desk.requests.map((r) => (ids.includes(r.id) ? f(r) : r)) } });

function One({ m, desk, update, many }: { m: Member; desk: Desk; update: Update; many: boolean }) {
  const { request: r, forecast: f } = m, k = KINDS[r.kind];
  const [editing, setEditing] = useState(false);
  const save = (next: WorkRequest) => { setEditing(false); update(`Changed "${next.title}"`, (s) => edit(s, [r.id], () => next)); };
  const remove = () => update(`Removed "${r.title}"`, (s) => ({ ...s, desk: { ...s.desk, requests: s.desk.requests.filter((x) => x.id !== r.id) } }));
  return (
    <section>
      {many && <h3>{r.title}</h3>}
      <p className="sum">{r.kind === "speed"
        ? <>Non-branded visits × {usd2(visitWorth(true, desk.settings))} a visit × {desk.settings.speedLift}% more orders × {pct0(f.factor)} record = <b>{usd(f.value)}</b> by week {HORIZON_WEEKS}.</>
        : <>Full gain {num(f.full)} visits × {pct0(f.factor)} of such gains came true = <b>{num(f.visits)} visits a month</b>. At {usd2(visitWorth(f.shop, desk.settings))} each, from week {k.lagWeeks} to week {HORIZON_WEEKS}: <b>{usd(f.value)}</b>.</>}
        <span className="muted"> Full gain means {k.rule}.</span></p>
      {f.warnings.map((w) => <p key={w} className="warn">{w}</p>)}
      {f.brandedClicks > 0 && <p>{num(f.brandedClicks)} of {num(f.clicks)} clicks on these pages came from searches with the brand name and are left out.</p>}
      {f.lines.length > 0 && (
        <div className="scroll"><table>
          <thead><tr><th>Search</th><th>Page</th><th className="n">{r.kind === "new" ? "Searches" : "Impressions"}</th><th className="n">Position</th><th>AI Overview</th><th className="n">Full gain</th><th>Why</th></tr></thead>
          <tbody>{f.lines.slice(0, 30).map((l) => (
            <tr key={l.query + l.page}><td>{l.query}</td><td>{l.page.slice(l.page.indexOf("/")) || "/"}</td><td className="n">{num(l.impressions)}</td>
              <td className="n">{l.from ? l.from.toFixed(1) : "none"}{l.to && l.to !== l.from ? ` → ${l.to.toFixed(1)}` : ""}</td><td>{l.aio}</td><td className="n">{num(l.gain)}</td><td>{l.note}</td></tr>))}</tbody>
        </table></div>
      )}
      {f.lines.length > 30 && <p className="muted">{f.lines.length - 30} smaller searches are counted but not shown.</p>}
      {changesWording(r.kind) && <Wording key={r.wording} r={r} desk={desk} onUse={(wording) => save({ ...r, wording })} />}
      <div className="tools"><button onClick={() => setEditing(!editing)} aria-expanded={editing}>Edit request</button><button onClick={remove}>Remove</button></div>
      {editing && <RequestForm start={r} label="Save and rank again" onSave={save} onCancel={() => setEditing(false)} />}
    </section>
  );
}
const usd2 = (n: number) => `$${n.toFixed(2)}`;
const pct0 = (n: number) => `${Math.round(n * 100)}%`;

function Wording({ r, desk, onUse }: { r: WorkRequest; desk: Desk; onUse: (w: string) => void }) {
  const product = isProductPage(r, desk.settings);
  const [text, setText] = useState(r.wording);
  const [from, setFrom] = useState("");
  const [busy, setBusy] = useState(false);
  const check = checkClaims(text, product);
  const suggest = async () => {
    setBusy(true);
    let why = "The model did not answer";
    try {
      const res = await fetch("/api/reword", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ wording: text, product }) });
      if (res.ok) {
        const a = (await res.json()) as { text: string; source: string; reason: string };
        why = a.reason || acceptModelWording(a.text, text, product);
        if (!why) { setText(a.text); setFrom(`Written by the ${a.source} and passed by the claims check.`); setBusy(false); return; }
      }
    } catch { /* offline: the rule below answers */ }
    setText(saferWording(text, product)); setFrom(`Written by a fixed rule, not by a model. ${why}.`); setBusy(false);
  };
  return (
    <div className={`wording ${check.level}`}>
      <label>Planned wording {product ? "(beside a product)" : "(article)"}
        <textarea rows={2} maxLength={300} value={text} disabled={busy} onChange={(e) => { setText(e.target.value); setFrom(""); }} /></label>
      <p><strong>{LEVEL[check.level]}.</strong> {check.say}{check.found.length > 0 && <>: {check.found.map((w) => <mark key={w}>{w}</mark>)}</>}</p>
      {from && <p role="status">{from}</p>}
      <div className="tools">
        {(check.level === "stop" || check.level === "review") && text.trim() && <button onClick={suggest} disabled={busy}>{busy ? "Asking..." : "Suggest safer wording"}</button>}
        {text !== r.wording && <button className="primary" disabled={busy} onClick={() => onUse(text.trim())}>Use this wording</button>}
      </div>
      <small className="muted">A first sort so the claims team sees the right items first. It is not legal advice and does not replace their decision.</small>
    </div>
  );
}
