import { useEffect, useMemo, useRef, useState } from "react";
import { evaluate, list, money, openIncidents, releaseNote, requestCsv } from "./domain/advice";
import { showDay, weekStart } from "./domain/dates";
import { type Inbound, writeInbound, writeWaves } from "./domain/files";
import { FILE_KINDS, loadAll } from "./domain/load";
import { HORIZON, type Wave } from "./domain/plan";
import { FIX_KINDS, FIX_NAMES, type Rules } from "./domain/rules";
import { FILE_NAMES, FilesDialog } from "./Files";
import { type Cell, CellDetail, PlanGrid } from "./Plan";
import { Causes, type Filter, Fixes, Serials, StockProof, bestText } from "./Stock";
import { useDesk } from "./store";
import { NumberField, download } from "./ui";

export function App() {
  const { state, kept, patch, decide, reset } = useDesk();
  const { data, problems } = useMemo(() => loadAll(state.files, state.today), [state.files, state.today]);
  const board = useMemo(() => evaluate(data, state.rules, state.decisions, state.pins), [data, state.rules, state.decisions, state.pins]);
  const [picked, setPicked] = useState<Cell | null>(null);
  const [filter, setFilter] = useState<Filter>("shelf");
  const [files, setFiles] = useState(false);
  const [note, setNote] = useState(false);
  const serials = useRef<HTMLElement>(null);
  const detail = useRef<HTMLDivElement>(null);

  const cell = picked && data.waves.some((w) => w.id === picked.id) ? picked : { id: (board.held[0]?.wave ?? data.waves[0])?.id ?? "", week: 1 };
  const show = (f: Filter) => { setFilter(f); serials.current?.scrollIntoView({ behavior: "smooth", block: "start" }); };
  const pick = (c: Cell) => {
    setPicked(c);
    // On a narrow screen the answer is below the table, out of sight.
    if (matchMedia("(max-width: 1100px)").matches) detail.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const noSlot = data.waves.filter((w) => board.plan.weeks[w.id] === null);
  const setWave = (w: Wave) => patch({ files: { ...state.files, waves: writeWaves(data.waves.map((x) => (x.id === w.id ? w : x))) } });
  const setInbound = (i: number, o: Inbound) => patch({ files: { ...state.files, inbound: writeInbound(data.inbound.map((x, k) => (k === i ? o : x))) } });
  const unpin = (id: string) => { const { [id]: _, ...rest } = state.pins; patch({ pins: rest }); };

  const sum = (k: "reported" | "usable") => Object.values(board.stock.models).reduce((s, m) => s + m[k], 0);
  const incidents = openIncidents(board, state.decisions);
  const best = bestText(board);
  const unread = FILE_KINDS.filter((k) => problems[k].length);
  const names = (ws: Wave[]) => list(ws.map((w) => w.id));
  const headline = board.release.length ? `Release ${names(board.release)} this week.` : "Release nothing this week.";
  const hold = board.held.length ? ` Hold ${names(board.held.map((h) => h.wave))}.` : "";
  const text = note ? releaseNote(data, board, state.decisions) : "";

  return (
    <>
      <header>
        <div><strong>Terminal Wave Release Desk</strong><span>Report of {showDay(state.today)}</span></div>
        <nav>
          <button onClick={() => setFiles(true)}>Your files</button>
          <button onClick={() => setNote(true)}>Release note</button>
          <button onClick={() => { reset(); setPicked(null); setFilter("shelf"); }}>Reset sample data</button>
        </nav>
      </header>
      <main>
        {incidents.length > 0 && (
          <div className="alarm" role="alert">
            <p><b>{incidents.length === 1 ? "1 security case is open." : `${incidents.length} security cases are open.`}</b> {incidents[0].serial}: {incidents[0].findings[0].text}.</p>
            <button onClick={() => show(incidents[0].findings[0].code)}>Show the case</button>
          </div>
        )}
        <section className="decision">
          <div>
            <p className="what">For whoever runs the payment terminal estate: which groups of merchants get their new terminals this week, and which must wait.{state.mine.length === 0 && " The data here is invented."}</p>
            <h1>{headline}{hold}</h1>
            <p>
              The warehouse says <b>{sum("reported")}</b> payment {sum("reported") === 1 ? "terminal is" : "terminals are"} ready to ship. Matched by serial number against the device register and card sales, <b>{sum("usable")}</b> {sum("usable") === 1 ? "is" : "are"}.
              {board.onTotal.short > 0 && <> On the warehouse's own total, {names(board.onTotal.release)} would leave this week, and <b>{board.onTotal.short}</b> of those terminals are not there to send without using the stock kept for swapping broken ones.</>}
              {noSlot.length > 0 && <> {names(noSlot)} {noSlot.length === 1 ? "has" : "have"} no possible week in the next {HORIZON}.</>}
            </p>
            {state.mine.length > 0 && <p className="quiet">Your files in use: {list(state.mine.map((k) => FILE_NAMES[k]))}. {state.mine.length < FILE_KINDS.length && `Still the sample: ${list(FILE_KINDS.filter((k) => !state.mine.includes(k)).map((k) => FILE_NAMES[k]))}.`}</p>}
            {!kept && <p className="bad">Your files are too large for this browser tab to keep. After a reload the sample is back.</p>}
            {unread.length > 0 && <p className="quiet">Rows that could not be read in full: {list(unread.map((k) => `${problems[k].length} in ${FILE_NAMES[k]}`))}.</p>}
          </div>
          <div className="advice">
            <h2>What to order from the warehouse</h2>
            <p>{best.text}</p>
            {best.act && <button className="main" onClick={() => decide({ fixes: best.act! })}>Order this set</button>}
            <p className="quiet">Ordering here changes the plan only. To tell the warehouse, send the release note.</p>
            <p className="total">Cost of delay now <b>{money(board.plan.cost)}</b></p>
          </div>
        </section>

        <section>
          <h2>When each migration wave can ship</h2>
          <p>Pick any week to see what stands in the way and what it would cost to ship then. Green ships on time, amber ships late. P60 −54 means 54 terminals of model P60 too few.</p>
          {!board.plan.exact && <p className="bad">There are too many combinations to check them all. This is the best plan found, not proven to be the cheapest.</p>}
          {board.plan.broken.map((id) => (
            <p className="bad" key={id}>{id} was locked for {weekStart(state.today, state.pins[id])}. That can no longer be kept, so the lock is off. <button onClick={() => unpin(id)}>Remove it</button></p>
          ))}
          <div className="plan">
            <PlanGrid board={board} today={state.today} picked={cell} onPick={pick} />
            <div ref={detail}><CellDetail board={board} today={state.today} picked={cell} onWave={setWave} onUnpin={unpin}
              onPin={(c) => { setPicked(c); const { [c.id]: _, ...rest } = state.pins; patch({ pins: { ...rest, [c.id]: c.week } }); }} /></div>
          </div>
        </section>

        <section className="pair wide">
          <div>
            <h2>Fixes the warehouse can do</h2>
            <Fixes board={board} onFixes={(fixes) => decide({ fixes })} />
          </div>
          <div>
            <h2>Inbound orders</h2>
            <div className="scroll"><table><thead><tr><th>Order</th><th>Model</th><th>Units</th><th>Arrives in week</th></tr></thead>
              <tbody>{data.inbound.map((o, i) => (
                <tr key={`${o.order}-${i}`}><td>{o.order}</td><td>{o.model}</td>
                  <td><NumberField hideLabel label={`Units on ${o.order}`} value={o.units} onChange={(n) => setInbound(i, { ...o, units: n })} /></td>
                  <td><NumberField hideLabel label={`Arrival week of ${o.order}`} value={o.week} min={1} max={52} onChange={(n) => setInbound(i, { ...o, week: n })} /></td></tr>
              ))}</tbody></table></div>
          </div>
        </section>

        <section>
          <h2>From {sum("reported")} on the report to {sum("usable")} proven</h2>
          <div className="pair"><div><StockProof board={board} /><p className="quiet">Counted in lines of the warehouse report. A serial listed twice is two lines. Kept for swaps: enough to replace broken terminals until the next delivery in {Math.round(state.rules.cover * 100)} of 100 cases.</p></div><Causes board={board} onShow={show} /></div>
        </section>

        <section ref={serials}>
          <div className="row"><h2>Serial by serial</h2><button onClick={() => download("serial-findings.csv", requestCsv(data, board, state.decisions))}>Download all findings</button></div>
          <Serials board={board} data={data} decisions={state.decisions} filter={filter} onFilter={setFilter} decide={decide} />
        </section>

        <RulesForm rules={state.rules} onChange={(rules) => patch({ rules })} />
        <footer>All data in the sample is invented. Your files and decisions stay in this browser tab.</footer>
      </main>
      <FilesDialog state={state} open={files} onClose={() => setFiles(false)} onUse={(p) => { patch(p); setFilter("shelf"); }} />
      <NoteDialog open={note} text={text} onClose={() => setNote(false)} />
    </>
  );
}

function NoteDialog({ open, text, onClose }: { open: boolean; text: string; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const [copied, setCopied] = useState("");
  useEffect(() => { if (open && !ref.current?.open) { setCopied(""); ref.current?.showModal(); } if (!open) ref.current?.close(); }, [open]);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); }
    catch { area.current?.select(); setCopied("The browser refused. The text is selected, copy it by hand."); }
  };
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="note-title">
      <div className="row"><h2 id="note-title">Release note</h2><button onClick={onClose}>Close</button></div>
      <p>Written from the plan on the screen, for the business units and the warehouse.</p>
      <textarea ref={area} readOnly value={text} aria-label="Release note text" />
      <div className="row start"><button className="main" onClick={() => void copy()}>Copy</button><button onClick={() => download("release-note.txt", text)}>Download</button><span role="status">{copied}</span></div>
    </dialog>
  );
}

function RulesForm({ rules, onChange }: { rules: Rules; onChange: (r: Rules) => void }) {
  return (
    <details>
      <summary>Rules behind the plan</summary>
      <div className="fields">
        <NumberField label="Terminals the warehouse can stage in a week" value={rules.stagingPerWeek} max={100_000} onChange={(n) => onChange({ ...rules, stagingPerWeek: n })} />
        <label className="field"><span>Swap stock lasts until resupply in</span>
          <select value={rules.cover} onChange={(e) => onChange({ ...rules, cover: Number(e.target.value) })}>
            <option value={0.9}>90 of 100 cases</option><option value={0.95}>95 of 100 cases</option><option value={0.99}>99 of 100 cases</option>
          </select></label>
        <NumberField label="Merchants that must confirm, %" value={Math.round(rules.confirmShare * 100)} max={100} onChange={(n) => onChange({ ...rules, confirmShare: n / 100 })} />
        <NumberField label="Merchants per wave that confirm in a week" value={rules.confirmPace} max={10_000} onChange={(n) => onChange({ ...rules, confirmPace: n })} />
        <NumberField label="Shipped and silent after days" value={rules.silentDays} max={365} onChange={(n) => onChange({ ...rules, silentDays: n })} />
        <NumberField label="Return overdue after days" value={rules.overdueDays} max={365} onChange={(n) => onChange({ ...rules, overdueDays: n })} />
        {FIX_KINDS.map((k) => (
          <div className="two" key={k}>
            <NumberField label={`Weeks for ${FIX_NAMES[k]}`} value={rules.fixes[k].weeks} max={12} onChange={(n) => onChange({ ...rules, fixes: { ...rules.fixes, [k]: { ...rules.fixes[k], weeks: n } } })} />
            <NumberField label="Fee each, $" value={rules.fixes[k].fee} max={10_000} step={0.01} onChange={(n) => onChange({ ...rules, fixes: { ...rules.fixes, [k]: { ...rules.fixes[k], fee: n } } })} />
          </div>
        ))}
      </div>
    </details>
  );
}
