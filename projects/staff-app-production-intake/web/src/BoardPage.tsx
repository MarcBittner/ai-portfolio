import { api, message } from "./api";
import type { Change } from "./App";
import { Num } from "./Num";
import { DECISIONS, listed, many, money, withoutAcceptance, withPin } from "./state";
import type { Board, Decision, Row, State } from "./types";

const LIMIT_LABEL = { engineer: "Engineer hours", security: "Security review hours", support: "Support hours a month" };

export function BoardPage({ state, board, change, onError }:
  { state: State; board: Board; change: Change; onError: (m: string) => void }) {
  const taken = board.rows.filter((r) => r.decision === "take").length;
  const groups = (Object.keys(DECISIONS) as Decision[]).map((d) => ({ d, rows: board.rows.filter((r) => r.decision === d) }))
    .filter((g) => g.rows.length);

  async function download() {
    try {
      const url = URL.createObjectURL(new Blob([await api.record(state)], { type: "text/markdown" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: `app-decisions-${board.today}.md` });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { onError(message(e)); }
  }

  return (
    <>
      <div className="lead">
        <h1>{many(board.waiting, "app")} built by staff {board.waiting === 1 ? "wants" : "want"} to go into production. This cycle has
          room for {taken || "none"}.</h1>
        <p>For the person who decides what the engineers take on. Colleagues built these with AI assistants. The intake form says what
          each app does, the code shows what it really does, and the plan below follows the code.
          {board.stops.length > 0 ? " Start with the red box." : " Press an app to see the evidence."}</p>
      </div>

      {board.stops.map((s) => (
        <section className="stop" key={s.id}>
          <div>
            <h2>Switch off today: {s.name}</h2>
            <p>{many(s.people, "person uses", "people use")} it now.</p>
            <ul>{s.findings.map((f) => <li key={f.message}>{f.message} <code>{f.file}:{f.line}</code></li>)}</ul>
          </div>
          <a className="button danger" href={`#/app/${s.id}`}>Open the evidence</a>
        </section>
      ))}

      {board.impossible.length > 0 && (
        <p className="alert" role="alert">No plan fits. The apps you put in the plan need {listed(board.impossible.map((x) =>
          `${x.needs} ${x.name} and you have ${x.have}`))}. Take one of them out or raise the limit.</p>
      )}

      <section className="limits" aria-label="Limits of this cycle">
        {board.limits.map((l) => {
          const lever = board.levers.find((x) => x.limit === l.id);
          return (
            <div key={l.id}>
              <h2>{LIMIT_LABEL[l.id]}</h2>
              <p className="used"><b>{l.used}</b> used of <Num hide label={LIMIT_LABEL[l.id]} value={l.have} max={100000}
                onChange={(n) => change((s) => ({ ...s, limits: { ...s.limits, [l.id]: n } }))} /></p>
              <div className="bar" aria-hidden><i style={{ width: `${l.have ? Math.min(100, (l.used / l.have) * 100) : 0}%` }} /></div>
              <p className="lever">{lever
                ? <>{lever.extra} more would bring in {listed(lever.adds)}{lever.drops.length > 0 && <> in place of {listed(lever.drops)}</>},
                  worth <b>{money(lever.gain)}</b> more a year.</>
                : l.used < l.have ? "Not what holds the plan back." : "More of this alone changes nothing."}</p>
            </div>
          );
        })}
        <div className="worth">
          <h2>First-year worth of the plan</h2>
          <p className="used"><b>{money(board.value)}</b></p>
          {board.pin_cost > 0
            ? <p className="lever">The apps you put in cost <b>{money(board.pin_cost)}</b> a year
              {board.pin_pushes_out.length > 0 && <>. They push out {listed(board.pin_pushes_out)}</>}.</p>
            : <p className="lever">The best that fits all three limits. Hours saved, less the cost to finish, run and support.</p>}
          <button onClick={download}>Download decision record</button>
        </div>
      </section>

      <div className="scroll">
        <table className="plan">
          <thead><tr><th>App</th><th>Tier: form → code</th><th className="n">Hours to finish</th><th className="n">Security</th>
            <th className="n">Support a month</th><th className="n">First-year worth</th><th>Why</th><th /></tr></thead>
          {groups.map((g) => (
            <tbody key={g.d} className={g.d}>
              <tr className="group"><th colSpan={8}>{DECISIONS[g.d]} <span>{g.rows.length}</span></th></tr>
              {g.rows.map((r) => <PlanRow key={r.id} r={r} pin={() => change((s) => withPin(s, r.id))} />)}
            </tbody>
          ))}
        </table>
      </div>

      <h2>Accepted risks</h2>
      {board.accepted.length === 0 ? <p>None. Open an app to accept a gap for a limited time.</p> : (
        <div className="scroll">
          <table className="risks">
            <thead><tr><th>App</th><th>Gap</th><th>Accepted by</th><th>Until</th><th>What protects people instead</th><th className="n">Hours still due</th><th /></tr></thead>
            <tbody>{board.accepted.map((a) => (
              <tr key={a.app + a.control}>
                <td><a href={`#/app/${a.app}`}>{a.name}</a></td>
                <td data-label="Gap">{a.control} {a.title}</td>
                <td data-label="Accepted by">{a.by}</td>
                <td data-label="Until">{a.state === "active" ? <>{a.until}<br /><small>{many(a.days, "day")} left</small></>
                  : a.state === "closed" ? <>{a.until}<br /><small>Gap closed, no longer needed</small></>
                    : <b className="bad">{a.note}</b>}</td>
                <td data-label="Instead">{a.instead}</td>
                <td className="n" data-label="Hours still due">{a.state === "closed" ? 0 : a.hours}</td>
                <td><button className="link" onClick={() => change((s) => withoutAcceptance(s, a.app, a.control))}>Withdraw</button></td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
    </>
  );
}

function PlanRow({ r, pin }: { r: Row; pin: () => void }) {
  return (
    <tr>
      <td><a href={`#/app/${r.id}`}><b>{r.name}</b></a><small>{r.builder}{r.live && " · in use now"}</small>
        {r.stop && <span className="tag bad">Switch off today</span>}</td>
      <td data-label="Tier: form → code">{r.form_tier === r.tier ? <>{r.tier}</> : <b className="bad">{r.form_tier} → {r.tier}</b>}</td>
      <td className="n" data-label="Hours to finish">{r.engineer}</td><td className="n" data-label="Security">{r.security}</td>
      <td className="n" data-label="Support a month">{r.support}</td><td className="n" data-label="First-year worth">{money(r.net)}</td>
      <td className="why">{r.why}.</td>
      <td>{(["take", "wait", "decline"].includes(r.decision) || r.pinned) &&
        <button className="link" aria-pressed={r.pinned} onClick={pin}>{r.pinned ? "Let the rules decide" : r.decision === "take" ? "Keep in plan" : "Put in plan"}</button>}</td>
    </tr>
  );
}
