import { api } from "./api";
import { NumberField, save } from "./Field";
import type { Board, Own, Result, Roster, Service } from "./types";
import { calls, headline, outcome, seeWhy, verdict, type Source } from "./view";

type State = { services: Service[]; roster: Roster; own: Own | null };

export function BoardView({ board, state, source, busy, onChange, onError }: {
  board: Board; state: State; source: Source; busy: boolean; onChange: (edit: (s: State) => State) => void; onError: (e: string) => void;
}) {
  const { plan } = board;
  const first = board.services.find((s) => !s.ready);
  const { roster } = state;
  const set = (part: Partial<Roster>) => onChange((s) => ({ ...s, roster: { ...s.roster, ...part } }));
  const note = async () => {
    try {
      save("pager-handover-note.md", await api.note(state));
    } catch (e) {
      onError((e as Error).message);
    }
  };
  return (
    <>
      <section className="lead">
        <p className="period">For the SRE lead who takes on-call over from product teams</p>
        <h1>{headline(board, source)}</h1>
        <p className="sub">This gate replays every service's Datadog monitors against its incidents from {board.from} to {board.to}. {calls(board)} A
          service whose outages page nobody is not ready to hand over.</p>
        {first && <a className="go" href={`#${first.name}`}>{seeWhy(first.name)}</a>}
      </section>

      <section className="plan" aria-label="Decision">
        <div className="answer">
          <h2>Whose pager can SRE take this sprint?</h2>
          <p className="take">{plan.take.length ? plan.take.map((n) => <strong key={n}>{n}</strong>) : <strong className="none">None yet</strong>}</p>
          <dl>
            <Meter label="First-line work a week" value={plan.hours} limit={roster.hours} unit="h" />
            <Meter label="Nights with a page, whole period" value={plan.nights} limit={plan.allowed_nights} unit="" />
            <div><dt>Each person is on call</dt>
              <dd className={plan.round_the_clock ? "" : "over"}>{plan.people < 2 ? "every week" : `1 week in ${plan.people}`}
                <small>{plan.round_the_clock ? "limit 1 in 4" : "under 4 people: working hours only"}</small></dd></div>
          </dl>
          {plan.next.length > 0 && (
            <div className="next">
              <h3>What repairing one service would change</h3>
              <ul>{plan.next.map((n) => (
                <li key={n.name}><a href={`#${n.name}`}>{n.name}</a> repaired: SRE takes {n.hours} h a week off product teams instead of {plan.hours} h
                  {n.waits.length > 0 && <>, but {n.waits.join(", ")} would wait</>}.</li>
              ))}</ul>
              <small>Counted with the nights each service has today.</small>
            </div>
          )}
        </div>
        <fieldset>
          <legend>Who holds the pager, and what it may cost</legend>
          <label><span>SRE engineers</span><NumberField label="SRE engineers" value={roster.sre} max={50} whole onCommit={(v) => set({ sre: v })} /></label>
          <label><span>Borrowed from product teams</span><NumberField label="Borrowed from product teams" value={roster.borrowed} max={50} whole onCommit={(v) => set({ borrowed: v })} /></label>
          <label><span>First-line hours SRE can give a week</span><NumberField label="First-line hours SRE can give a week" value={roster.hours} max={2000} onCommit={(v) => set({ hours: v })} /></label>
          <label><span>Nights a person may be woken a month</span><NumberField label="Nights a person may be woken a month" value={roster.nights_per_month} max={31} onCommit={(v) => set({ nights_per_month: v })} /></label>
          <label><span>Take first</span>
            <select value={roster.goal} onChange={(e) => set({ goal: e.target.value as Roster["goal"] })}>
              <option value="hours">What frees most product hours</option>
              <option value="tier">What residents depend on most</option>
            </select></label>
          <button className="quiet" onClick={note} disabled={busy}>Download handover note</button>
        </fieldset>
      </section>

      <section className="services">
        <div className="title-row">
          <h2>Every monitor, replayed over the period</h2>
          <ul className="legend">
            <li><Mark kind="paged" /> paged in time</li><li><Mark kind="missed" /> late or silent</li>
            <li><Mark kind="false" /> page with nothing wrong</li>
          </ul>
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>Service</th><th className="strip-col">Incidents and pages</th><th className="num">Paged in time</th>
              <th className="num">False pages</th><th className="num">Nights woken</th><th className="num">First-line h a week</th><th>Verdict</th></tr></thead>
            <tbody>
              {board.services.map((s) => {
                const v = verdict(board, s);
                return (
                  <tr key={s.name}>
                    <th scope="row"><a href={`#${s.name}`}>{s.name}</a><small>{s.about}</small>
                      <small>Tier {s.tier}, page within {s.limit} min{s.team && `. Team: ${s.team}`}</small></th>
                    <td className="strip-cell"><Strip s={s} minutes={board.minutes} /></td>
                    <td className="num" data-label="Paged in time">{s.incidents.filter((i) => i.status === "paged").length} of {s.incidents.length}</td>
                    <td className="num" data-label="False pages">{s.false_pages}</td>
                    <td className="num" data-label="Nights woken">{s.nights.length}</td>
                    <td className="num" data-label="First-line h a week"><NumberField label={`First-line hours of ${s.name}`} value={s.hours} max={500}
                      onCommit={(hours) => onChange((all) => ({ ...all, services: all.services.map((x) => (x.name === s.name ? { ...x, hours } : x)) }))} /></td>
                    <td className="verdict"><a href={`#${s.name}`} className={`tag ${v.tone}`}>{v.label}</a><p>{v.why}</p></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Meter({ label, value, limit, unit }: { label: string; value: number; limit: number; unit: string }) {
  return (
    <div><dt>{label}</dt>
      <dd>{value}{unit && ` ${unit}`} <small>of {limit}{unit && ` ${unit}`}</small>
        <span className="meter"><i style={{ width: `${limit ? Math.min(100, (100 * value) / limit) : 0}%` }} /></span></dd></div>
  );
}

function Mark({ kind }: { kind: "paged" | "missed" | "false" }) {
  return <svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true"><Shape kind={kind} /></svg>;
}

function Shape({ kind }: { kind: "paged" | "missed" | "false" }) {
  if (kind === "false") return <line y1={-5} y2={5} className="m-false" />;
  if (kind === "paged") return <circle r={5} className="m-paged" />;
  return <g className="m-missed"><circle r={6} /><path d="M-2.4-2.4 2.4 2.4M2.4-2.4-2.4 2.4" /></g>;
}

function Strip({ s, minutes }: { s: Result; minutes: number }) {
  const W = 300;
  const x = (m: number) => 8 + ((W - 16) * m) / minutes;
  return (
    <svg className="strip" viewBox={`0 0 ${W} 34`} role="img"
      aria-label={`${s.name}: ${s.incidents.map((i) => `${i.id} ${outcome(i, s.limit)}`).join(", ")}. ${s.false_pages} false pages.`}>
      <line x1={8} x2={W - 8} y1={13} y2={13} className="base" />
      {s.marks.filter((m) => m.false).map((m, n) => <g key={n} transform={`translate(${x(m.at)} 27)`}><Shape kind="false" /></g>)}
      {s.incidents.map((i) => (
        <g key={i.id} transform={`translate(${x(i.start)} 13)`}>
          <title>{`${i.id}, ${i.when}: ${i.summary}. ${outcome(i, s.limit)}.`}</title>
          <circle r={12} fill="transparent" /><Shape kind={i.status === "paged" ? "paged" : "missed"} />
        </g>
      ))}
    </svg>
  );
}
