import { useEffect, useMemo, useRef, useState } from "react";
import { CallNow, NumberField, RangeBar, scaleOf } from "./Bits";
import { Detail } from "./Detail";
import { type Analysis, addRows, analyse } from "./engine";
import { Own } from "./Own";
import { SAMPLE_DAY, samples } from "./sample";
import { type Saved, fresh, load, save } from "./store";
import type { Dataset, Job, Row, Rules } from "./types";
import { CALLS, money, scopeText, signupText, whole } from "./words";

const SAMPLES = samples();
const START = SAMPLES[0].data.change;
/** The open change is in the address, so back, reload and a sent link lead to it. */
const inAddress = () => window.location.hash.slice(1) || START.id;

export function App() {
  const [state, setState] = useState<Saved>(() => load(window.localStorage));
  const [extra, setExtra] = useState<Record<string, Row[]>>({});
  const [own, setOwn] = useState<Dataset | null>(null);
  const [ownOpen, setOwnOpen] = useState(false);
  const [selected, setSelected] = useState(inAddress);
  const [round, setRound] = useState(0);
  const cache = useRef(new Map<string, { key: unknown[]; a: Analysis }>());
  const detail = useRef<HTMLDivElement>(null);
  useEffect(() => save(window.localStorage, state), [state]);
  useEffect(() => {
    const go = () => setSelected(inAddress());
    window.addEventListener("popstate", go);
    return () => window.removeEventListener("popstate", go);
  }, []);

  const data = useMemo(() => {
    const list = SAMPLES.map(({ data: d, late }) => {
      const base = state.lateLoaded.includes(d.change.id) ? addRows(d, late).data : d;
      return extra[d.change.id] ? addRows(base, extra[d.change.id]).data : base;
    });
    return own ? [...list, extra[own.change.id] ? addRows(own, extra[own.change.id]).data : own] : list;
  }, [state.lateLoaded, extra, own]);

  const rows = useMemo(() => data.map((d) => {
    const id = d.change.id, cost = state.runCost[id] ?? d.change.runCost, read = state.read[id];
    const key = [d, state.rules, cost, read], old = cache.current.get(id);
    const now: Dataset = { ...d, change: { ...d.change, runCost: cost } };
    if (old && old.key.every((k, i) => k === key[i])) return { d: now, a: old.a };
    const byBusiness: Record<string, Job> = {};
    if (read) for (const [b, t] of Object.entries(d.answers)) if (Object.hasOwn(read, t.trim())) byBusiness[b] = read[t.trim()].job;
    const a = analyse(now, state.rules, byBusiness);
    cache.current.set(id, { key, a });
    return { d: now, a };
  }), [data, state.rules, state.runCost, state.read]);

  const known = rows.filter((r) => r.a.call.kind !== "no-call");
  const asked = known.filter((r) => r.d.change.ask === "ship").reduce((s, r) => s + r.a.whole.mean, 0);
  const advised = known.reduce((s, r) => s + r.a.call.value, 0);
  const waiting = rows.length - known.length;
  const shipping = known.filter((r) => r.a.call.kind.startsWith("ship")).length;
  const at = scaleOf(known.map((r) => r.a.whole));
  const current = rows.find((r) => r.d.change.id === selected) ?? rows[0];
  const id = current.d.change.id;
  const sample = SAMPLES.find((s) => s.data.change.id === id);
  const rule = (k: keyof Rules) => (n: number) => setState((s) => ({ ...s, rules: { ...s.rules, [k]: n } }));

  const showDetail = () => requestAnimationFrame(() => detail.current?.scrollIntoView({ behavior: "smooth" }));
  const open = (next: string) => {
    if (next !== inAddress()) window.history.pushState(null, "", `#${next}`);
    setSelected(next);
    showDetail();
  };
  const reset = () => { window.history.replaceState(null, "", window.location.pathname); setState(fresh()); setExtra({}); setOwn(null); setOwnOpen(false); setSelected(START.id); setRound((n) => n + 1); };
  const loadOwn = (d: Dataset) => {
    const drop = <T,>(r: Record<string, T>) => Object.fromEntries(Object.entries(r).filter(([k]) => k !== d.change.id));
    setState((s) => ({ ...s, read: drop(s.read), approved: drop(s.approved), runCost: drop(s.runCost) }));
    setExtra(drop);
    setOwn(d); setOwnOpen(false); setRound((n) => n + 1); open(d.change.id);
  };

  return (
    <main>
      <header>
        <p className="eyebrow">Self-serve listings and promoted events. Monday, {SAMPLE_DAY}. Invented data.</p>
        <h1>{shipping} of {rows.length} product changes earned a rollout. More signups did not decide it.</h1>
        <p className="lead">For whoever answers for self-serve revenue. Every change ran in some towns while matched towns went without it. This desk works out what each change really earned, and says where to ship it, where to stop it and what to test longer.</p>
        <div className="sums">
          <p><strong>{money(asked)}</strong> a year if you ship what the teams ask for</p>
          <p><strong>{money(advised)}</strong> a year if you follow the calls below</p>
          {waiting > 0 && <p><strong>{waiting}</strong> left out of both, its billing is incomplete</p>}
        </div>
        <div className="buttons">
          <button className="primary" onClick={() => open(START.id)}>Start with the $9 offer</button>
          <button onClick={() => setOwnOpen((o) => !o)} aria-expanded={ownOpen}>Check your own test</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>

      {ownOpen && <Own onLoad={loadOwn} onClose={() => setOwnOpen(false)} />}

      <section>
        <p className="hint">Money kept is what the change towns paid, less refunds and fees, against the towns that went without (the holdout). The dot is the best estimate, the bar is the likely range and the line is zero.</p>
        <div className="scroll"><table className="sheet stack">
          <thead><tr><th>Change under test</th><th>What the team sees</th><th>Money kept a year, if shipped everywhere</th><th>The call</th></tr></thead>
          <tbody>{rows.map(({ d, a }) => {
            const c = d.change, done = state.approved[c.id];
            return (
              <tr key={c.id} className={c.id === id ? "selected" : ""} onClick={() => open(c.id)}>
                <th scope="row"><button className="link" aria-pressed={c.id === id}>{c.name}</button><small>{c.product}. Team wants to {c.ask} it.</small></th>
                <td data-label="What the team sees">{signupText(a)}</td>
                <td data-label="Money kept a year, if shipped everywhere" className="wide">{a.call.kind === "no-call" ? <span className="soft">Not known yet</span> : <RangeBar e={a.whole} at={at} />}</td>
                <td data-label="The call"><span className={`tag ${a.call.kind}`}>{CALLS[a.call.kind]}</span><small>{a.call.kind === "ship-part" ? `Worth ${money(a.call.value)} ${scopeText(a.call.scope)}.` : a.call.kind === "no-call" ? "The billing file is incomplete." : a.call.losing.length && a.call.kind !== "ship" && a.call.kind !== "stop" ? "Take it out where it loses." : ""}{done && <b> Approved.</b>}</small></td>
              </tr>);
          })}</tbody>
        </table></div>
      </section>

      <div ref={detail} className="anchor">
        <Detail
          key={`${id}-${round}`} a={current.a} d={current.d} rules={state.rules} readings={state.read[id] ?? {}} approval={state.approved[id]}
          late={sample?.late.length && !state.lateLoaded.includes(id) ? sample.late : null}
          onSee={showDetail}
          onRead={(r) => setState((s) => ({ ...s, read: { ...s.read, [id]: r } }))}
          onLate={() => { const has = new Set(sample!.late.map((r) => r.id)); setExtra((x) => ({ ...x, [id]: (x[id] ?? []).filter((r) => !has.has(r.id)) })); setState((s) => ({ ...s, lateLoaded: [...s.lateLoaded, id] })); }}
          onRows={(add) => { const r = addRows(data.find((x) => x.change.id === id)!, add); setExtra((x) => ({ ...x, [id]: [...(x[id] ?? []), ...r.fresh] })); return r; }}
          onApprove={(x) => setState((s) => { const approved = { ...s.approved }; if (x) approved[id] = x; else delete approved[id]; return { ...s, approved }; })}
        />
      </div>

      <section className="panel">
        <h2>House rules</h2>
        <p className="hint">Change one and every call is worked out again.</p>
        <div className="fields">
          <NumberField label={`Running cost of ${current.d.change.name}`} unit="$ per town a month" value={current.d.change.runCost} min={0} max={10000} onChange={(n) => setState((s) => ({ ...s, runCost: { ...s.runCost, [id]: n } }))} />
          <NumberField label="Smallest win worth shipping" unit="$ a year" value={state.rules.minWin} min={0} max={100_000_000} onChange={rule("minWin")} />
          <label className="field"><span>How sure to be</span><select value={state.rules.confidence} onChange={(e) => rule("confidence")(Number(e.target.value))}>{[80, 90, 95].map((n) => <option key={n} value={n}>{n}% range</option>)}</select></label>
          <NumberField label="A newsletter is full at" unit="% of paid slots" value={state.rules.fullAt} min={1} max={100} onChange={rule("fullAt")} />
          <NumberField label="Unread money allowed in the split" unit="%" value={state.rules.unreadMax} min={0} max={100} onChange={rule("unreadMax")} />
          <NumberField label="Towns in the network" value={state.rules.networkTowns} min={12} max={100_000} whole onChange={rule("networkTowns")} />
          <NumberField label="Card fee" unit="%" value={state.rules.cardPercent} min={0} max={20} onChange={rule("cardPercent")} />
          <NumberField label="Card fee per payment" unit="$" value={state.rules.cardFixed} min={0} max={5} onChange={rule("cardFixed")} />
          <NumberField label="Fee per dispute" unit="$" value={state.rules.disputeFee} min={0} max={100} onChange={rule("disputeFee")} />
        </div>
        <CallNow name={current.d.change.name} a={current.a} onSee={showDetail} />
      </section>
      <footer>All towns, businesses, prices and results are invented. {whole(rows.reduce((s, r) => s + r.d.rows.length, 0))} billing rows are worked out in this browser. Your changes stay here and are not shared with other visitors.</footer>
    </main>
  );
}
