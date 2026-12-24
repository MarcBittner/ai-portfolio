import { useRef, useState } from "react";
import type { Action, Home, Hop, Investigation, Surface } from "./types";
import { homes, type HopState, hopStates, money, sameCause, span, statusWord } from "./view";

const HOPS: [Hop, string][] = [["feed", "Listing feed"], ["store", "Listing store"], ["index", "Search index"], ["page", "Page cache"]];
const HOP_WORDS: Record<HopState, string> = {
  right: "right", broke: "broke here", copied: "copied the error", unknown: "cannot tell",
};

function House({ id }: { id: string }) {
  const n = [...id].reduce((a, c) => a + c.charCodeAt(0) * 7, 0);
  const wall = ["#e8d9c3", "#d5dfd6", "#d9dce6", "#ead3cb"][n % 4], roof = ["#5b4a42", "#3f5363", "#6b4b3a", "#46564a"][(n >> 2) % 4];
  return (
    <svg viewBox="-100 0 400 84" aria-hidden="true" preserveAspectRatio="xMidYMax slice">
      <rect x="-100" width="400" height="84" fill="#dcebf3" /><rect x="-100" y="68" width="400" height="16" fill="#9db98a" />
      <rect x="52" y="38" width="96" height="34" fill={wall} /><path d="M42 40 100 12 158 40z" fill={roof} />
      <rect x="92" y="50" width="16" height="22" fill={roof} />
      <rect x="64" y="48" width="16" height="12" fill="#fff" /><rect x="120" y="48" width="16" height="12" fill="#fff" />
    </svg>
  );
}

const Pill = ({ status }: { status: Surface["status"] }) => <span className={`pill ${status ?? "none"}`}>{statusWord(status)}</span>;

function Screen({ home, s }: { home: Home; s: Surface }) {
  const wrong = s.state === "wrong", unclear = home.verdict === "conflict", waiting = wrong && home.verdict === "in_time";
  return (
    <figure className={unclear || waiting ? "screen unclear" : wrong ? "screen wrong" : "screen"}>
      <figcaption>{s.label}</figcaption>
      {s.id !== "dashboard" && <House id={home.home} />}
      <div className="listing">
        <Pill status={s.status} />
        <b>{money(s.price)}</b>
        <span>{home.address ?? home.home}</span>
        {s.id === "page" && s.status && <i className={s.status === "for_sale" ? "tour" : "tour off"}>
          {s.status === "for_sale" ? "Request a tour" : "Tours closed"}</i>}
        {s.id === "dashboard" && <span>Read straight from the listing store</span>}
      </div>
      <p className="mark">{unclear ? "Cannot tell" : waiting ? `Old for ${span(s.wrong_s)}, on its way` : wrong ? `Wrong for ${span(s.wrong_s)}` : "Right"}
        <span>{s.ver === null ? "nothing in the log" : `version ${s.ver}`}</span></p>
    </figure>
  );
}

function LogLines({ data, numbers }: { data: Investigation; numbers: number[] }) {
  return (
    <div className="scroll log" tabIndex={0}>
      {numbers.map((n) => <div key={n} className={n >= data.repaired_from ? "new" : ""}><b>{n}</b><code>{data.log[n]}</code></div>)}
    </div>
  );
}

interface Props {
  data: Investigation; busy: boolean; selected: string | null; canUndo: boolean;
  act: (a: Action, home: string) => void; select: (home: string) => void; undo: () => void; next: () => void;
}

export default function HomeView({ data, busy, selected, canUndo, act, select, undo, next }: Props) {
  const [guard, setGuard] = useState(false);
  const trace = useRef<HTMLElement>(null);
  const home = data.homes.find((h) => h.home === selected) ?? data.homes[0];
  const last = data.results.at(-1);
  const result = last && last.home === home.home ? last : null;
  const same = sameCause(data.homes, home);
  const states = hopStates(home);
  const broken = home.verdict === "wrong";
  const pending = home.verdict === "in_time";

  return (
    <div className="split">
      <ul className="list" aria-label="Homes">
        {data.homes.map((h) => (
          <li key={h.home}>
            <button className={h.verdict} aria-current={h === home ? "true" : undefined} onClick={() => select(h.home)}>
              <b>{h.address ?? h.home}</b>
              <span>{h.verdict === "wrong" ? h.faults[0]?.title : h.verdict === "conflict" ? "Ask the feed"
                : h.verdict === "in_time" ? "On its way" : "Up to date"}</span>
              <em>{h.verdict === "wrong" ? span(h.wrong_s) : ""}</em>
            </button>
          </li>
        ))}
      </ul>

      <article aria-busy={busy}>
        <div className="truth">
          <h2>{home.address ?? home.home}</h2>
          {home.verdict === "conflict" ? <p>{home.home}. The feed says two things about version {home.truth.ver}.</p>
            : <p>{home.home}. The feed says <Pill status={home.truth.status} /> <b>{money(home.truth.price)}</b>,
              version {home.truth.ver}, since {home.truth.at}.</p>}
          {home.harm && <p className={pending ? "harm calm" : "harm"}>{home.harm}</p>}
          {broken && <button className="primary" onClick={() => trace.current?.scrollIntoView({ block: "start" })}>
            See which step broke</button>}
        </div>
        <div className="screens">{home.surfaces.map((s) => <Screen key={s.id} home={home} s={s} />)}</div>

        <section ref={trace}>
          <h3>Where it went wrong</h3>
          <ol className="hops">
            {HOPS.map(([hop, label]) => {
              const state = pending && states[hop] !== "right" ? "waiting" : states[hop];
              return <li key={hop} className={state}><b>{label}</b><span>{state === "waiting" ? "waiting" : HOP_WORDS[states[hop]]}</span></li>;
            })}
          </ol>
          {!pending && home.faults.map((f) => (
            <div key={f.hop + f.cause}>
              <p><b>{f.title}.</b> {f.text}</p>
              <LogLines data={data} numbers={f.evidence} />
            </div>
          ))}
          {home.verdict === "right" && <p>Nowhere. All three screens show the newest version.</p>}
        </section>

        <section>
          <h3>Repair</h3>
          {home.plan.length > 0 && <>
            <ol className="plan">{home.plan.map((s) => <li key={s.type}>{s.text}</li>)}</ol>
            <div className="row">
              <button className="primary" disabled={busy} onClick={() => act({ type: "repair", homes: [home.home] }, home.home)}>
                Run the repair plan</button>
              {broken && same.length > 1 && <button disabled={busy}
                onClick={() => act({ type: "repair", homes: [...new Set([home.home, ...same.map((h) => h.home)])].slice(0, 200) }, home.home)}>
                Repair {same.length > 200 ? "the first" : "all"} {homes(Math.min(same.length, 200))} with this cause</button>}
            </div>
            <p className="hint">Or try the usual quick fixes first:</p>
          </>}
          {home.verdict === "conflict"
            ? <p>No repair is offered, because every one of them would be a guess.</p>
            : <div className="row">
                <button disabled={busy} onClick={() => act({ type: "evict", home: home.home }, home.home)}>Clear saved page</button>
                <button disabled={busy} onClick={() => act({ type: "reindex", home: home.home }, home.home)}>Reindex from store</button>
                {canUndo && <button disabled={busy} onClick={undo}>Undo last repair</button>}
              </div>}
          <div aria-live="polite">
            {result && <p className={result.fixed ? "result good" : "result bad"}>{result.message}</p>}
          </div>
          {home.verdict === "right" && home.late_message && (
            <div className="hold">
              <h3>Will it hold?</h3>
              <p>Queues can deliver a message twice. Send the older message {home.late_message} once more and see.</p>
              <label><input type="checkbox" checked={guard} onChange={(e) => setGuard(e.target.checked)} />{" "}
                Refuse older versions</label>
              <div className="row">
                <button disabled={busy} onClick={() => act({ type: "redeliver", home: home.home, guard }, home.home)}>
                  Send the old message again</button>
                <button onClick={next}>Compare code changes</button>
              </div>
            </div>
          )}
          <p className="hint">Repairs run on a copy rebuilt from the log. New log lines are marked in green.</p>
        </section>

        <details><summary>All {home.lines.length} log lines for this home</summary><LogLines data={data} numbers={home.lines} /></details>
      </article>
    </div>
  );
}
