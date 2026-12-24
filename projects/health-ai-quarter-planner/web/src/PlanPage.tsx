import { useEffect, useRef, useState } from "react";
import { getHires } from "./api";
import { Detail } from "./Detail";
import { Num } from "./Num";
import type { Decision, Hire, Load, Plan, Portfolio } from "./types";
import { WEEKS, lanes, money, sorted, verdict, weekDate } from "./view";

const weeks = Array.from({ length: WEEKS }, (_, i) => i + 1);

function Timeline({ d }: { d: Decision }) {
  if (d.status === "stop" || d.status === "hold") return <div className={`why ${d.status}`}>{d.reason}</div>;
  const rows = lanes(d.bars);
  return (
    <div className="lanes">
      {d.status === "late" && <div className="why late">{d.reason}</div>}
      {rows.map((lane, i) => <div className="lane" key={i}>
        {lane.map((b) => <span key={b.label + b.from} className={`bar ${b.kind}`} title={`${b.label}: week ${b.from} to ${b.to}`}
          style={{ gridColumn: `${b.from} / ${Math.min(b.to, WEEKS) + 1}` }}>{b.label}</span>)}
      </div>)}
      {d.live_week && <span className="due" title={`Due in week ${d.due_week}`} style={{ left: `${(d.due_week / WEEKS) * 100}%` }} />}
    </div>
  );
}

function LoadRow({ row, hire, portfolio, onChange }: { row: Load; hire: Hire | undefined; portfolio: Portfolio; onChange: (p: Portfolio) => void }) {
  const staff = portfolio.team[row.role] ?? { people: 0, run: 0 };
  return (
    <tr>
      <th scope="row">
        <div className="role">{row.name[0].toUpperCase() + row.name.slice(1)}s
          <label>people <Num label={`${row.name}s, people`} value={staff.people} max={50} step={0.5} width={62}
            onChange={(people) => onChange({ ...portfolio, team: { ...portfolio.team, [row.role]: { ...staff, people } } })} /></label>
        </div>
        <div className={row.listed > row.available ? "small over" : "small"}>
          list asks for {row.listed} weeks, {row.available} free</div>
        <div className="small" title={hire?.adds.join(", ")}>one more: {!hire ? "working it out" : hire.gain_k
          ? <><b>{hire.proven ? "" : "at least "}+{money(hire.gain_k)}</b></> : hire.proven ? "adds nothing" : "no gain found"}</div>
      </th>
      {row.weeks.map((w, i) => {
        const full = w.free > 0 && w.used >= w.free;
        const share = w.free ? Math.min(100, (w.used / w.free) * 100) : 0;
        const who = w.jobs.map((j) => `${j.name}: ${j.people}`).join("\n") || "Nobody booked";
        return <td key={i} className={full ? "cell full" : "cell"} title={who}
          style={{ background: `linear-gradient(to top, var(--${full ? "full" : "part"}) ${share}%, transparent ${share}%)` }}>
          {w.used}<small>/{w.free}</small></td>;
      })}
    </tr>
  );
}

export function PlanPage({ portfolio, plan, busy, selected, onSelect, onChange }: {
  portfolio: Portfolio; plan: Plan; busy: boolean; selected: string | null;
  onSelect: (id: string | null) => void; onChange: (p: Portfolio) => Promise<boolean>;
}) {
  const [copied, setCopied] = useState("");
  const [hires, setHires] = useState<Hire[]>([]);
  useEffect(() => {
    let live = true;
    setHires([]);
    getHires(portfolio).then((h) => live && setHires(h)).catch(() => undefined);
    return () => { live = false; };
  }, [portfolio]);
  const panel = useRef<HTMLDivElement>(null);
  const top = useRef<HTMLDivElement>(null);
  const changes = plan.changes;
  useEffect(() => {
    if (changes.length) top.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [changes]);
  const rows = sorted(plan.decisions);
  const current = plan.decisions.find((d) => d.id === selected);
  const work = portfolio.works.find((w) => w.id === selected);
  const tight = [...plan.load].sort((a, b) => b.listed / (b.available || 0.1) - a.listed / (a.available || 0.1))[0];
  const old = plan.list_order;

  const best = [...hires].sort((a, b) => b.gain_k - a.gain_k)[0];
  const note = best?.gain_k
    ? `${plan.note}\n\nOne more ${best.name} for the whole quarter would add ${money(best.gain_k)}: ${best.adds.join(" and ")}.` : plan.note;

  const open = (id: string) => {
    onSelect(id);
    if (window.innerWidth < 1100) setTimeout(() => panel.current?.scrollIntoView({ behavior: "smooth" }), 50);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(note);
      setCopied("Copied");
    } catch {
      setCopied("Select the text and copy it");
    }
    setTimeout(() => setCopied(""), 3000);
  };

  return (
    <>
      <section className="verdict" ref={top}>
        <h1>{verdict(plan.decisions)} of the {plan.decisions.length} pieces of AI work on the list</h1>
        <p>The list asks for {tight.listed} {tight.name} weeks and the team has {tight.available}. This is the mix that
          is worth most, meets its dates and breaks no data use agreement.</p>
        <dl>
          <div><dt>This plan</dt><dd><b>{money(plan.total_k)}</b> live on time, {plan.chosen.length} of {plan.decisions.length}</dd></div>
          <div><dt>Same list, worked from the top</dt><dd><b>{money(old.total_k)}</b> live on time, {old.on_time} of {plan.decisions.length}
            {old.wasted_weeks > 0 && <>, and <b>{old.wasted_weeks} build weeks</b> spent on work an agreement forbids as designed</>}</dd></div>
        </dl>
      </section>

      {plan.warnings.map((w) => <div className="error" key={w}>{w}</div>)}
      {!plan.complete && <div className="note">There are too many tight combinations to check them all. This plan holds, but
        a better one may exist.</div>}

      {plan.changes.length > 0 && <section className="changes" aria-live="polite">
        <h2>What your change did</h2>
        <ul>{plan.changes.map((c) => <li key={c.id}>
          <button className="link" onClick={() => open(c.id)}>{c.name}</button>{" "}
          {c.before_label === c.after_label ? <b>{c.after_label}</b> : <><s>{c.before_label}</s> <b className={`t-${c.after}`}>{c.after_label}</b></>}. {c.why}</li>)}</ul>
      </section>}

      <div className="split">
        <div className="scroll">
          <table className="board">
            <colgroup><col className="names" />{weeks.map((w) => <col key={w} />)}</colgroup>
            <thead><tr><th scope="col">AI work, and what to do with it<small>dashed red line: due date</small></th>
              {weeks.map((w) => <th scope="col" key={w}>{w}<small>{weekDate(plan.start, w)}</small></th>)}</tr></thead>
            <tbody>
              {rows.map((d) => <tr key={d.id} className={d.id === selected ? "work on" : "work"} onClick={() => open(d.id)}>
                <th scope="row">
                  <button className="link" aria-pressed={d.id === selected}>{d.name}</button>
                  <div><span className={`chip ${d.status}`}>{d.label}</span> <span className="small">{money(d.worth_k)}
                    {d.running && ", running"}{d.pinned && ", forced in"}</span></div>
                </th>
                <td colSpan={WEEKS}><Timeline d={d} /></td>
              </tr>)}
            </tbody>
            <thead><tr><th scope="col" colSpan={WEEKS + 1} className="sub">Who is busy: people booked out of people free, after running
              the platform and time away</th></tr></thead>
            <tbody>{plan.load.map((l) => <LoadRow key={l.role} row={l} hire={hires.find((h) => h.role === l.role)} portfolio={portfolio} onChange={onChange} />)}</tbody>
          </table>
        </div>
        <aside ref={panel}>
          {current && work
            ? <Detail key={work.id} decision={current} work={work} portfolio={portfolio} busy={busy} onChange={onChange} />
            : <div className="panel">
              <h2>Send these requests today</h2>
              {plan.requests.length === 0 && <p>Nothing to ask. No work in the plan waits for a data owner.</p>}
              {plan.requests.map((r) => <div className="request" key={r.agreement}>
                <b>{r.owner}</b> <span className="small">answer by the end of week {r.answer_week}</span>
                <ul>{r.asks.map((a) => <li key={a.work + a.rule}>{a.ask[0].toUpperCase() + a.ask.slice(1)}, for{" "}
                  <button className="link" onClick={() => open(a.work)}>{a.work_name}</button></li>)}</ul>
              </div>)}
              <p className="small">Pick a row to see the clauses behind a decision and the ways around them.</p>
            </div>}
          {current && <button onClick={() => onSelect(null)}>Close, show requests to send</button>}
        </aside>
      </div>

      <section className="panel">
        <div className="row"><h2>Decision note for the steering committee</h2>
          <button onClick={copy}>Copy note</button> <span role="status">{copied}</span></div>
        <pre>{note}</pre>
      </section>
    </>
  );
}
