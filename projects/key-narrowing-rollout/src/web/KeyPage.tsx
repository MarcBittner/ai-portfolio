import { useState } from "react";
import { call, clock, count, day, things, usePolled, type AppEvent, type AttackResult, type KeyDetail, type Overview, type Refused, type TraceView } from "./api.ts";
import { Act, Cells, Chip, Gateways, Names, Operation } from "./parts.tsx";

const text = (p: [string, string]) => `${p[0]} on ${p[1]}`;

export function KeyPage({ name, overview, refresh }: { name: string; overview: Overview; refresh: () => Promise<void> }) {
  const live = overview.seats.mine, { data: k, error, reload } = usePolled<KeyDetail>(`/api/keys/${name}`, live ? 1000 : 6000);
  if (!k) return <><p><a href="#/">All keys</a></p><p className="quiet">{error ?? "Loading the key…"}</p></>;
  const act = (path: string, body: unknown = {}) => async () => { await call(`/api/keys/${name}/${path}`, body); await Promise.all([reload(), refresh()]); };
  const a = k.analysis, fixed = k.state === "narrowed" || k.state === "revoked";
  const back = overview.events.find((e) => e.key === name && e.kind === "went back");
  const callers = Object.entries(overview.callers).filter(([agent]) => a.agents.some((x) => x.name === agent.split("/")[0]));

  return (
    <article>
      <p><a href="#/">All keys</a></p>
      <h1 className="keyname"><code>{name}</code> <Chip state={k.state} /></h1>
      <p className="lead">{k.know}</p>

      <section id="did">
        <h2>What it could do, and what it did</h2>
        <p>It can do <b>{k.couldDo}</b> things. In 90 days it did <b>{k.didToday}</b> of them{k.did > k.didToday ? <>, and <b>{k.did - k.didToday}</b> on names that no longer exist</> : null}, in {things(a.calls, "call")}. With the proposal <b>{k.goesAway}</b> go away.</p>
        <Cells could={k.could} used={a.usedToday} keeps={k.keeps} />
        <p className="key"><i className="used keeps" /> used, stays <i className="keeps" /> never used, stays <i className="used" /> used, goes away <i /> never used, goes away</p>
        {a.agents.length > 1 && <div className="note"><b>Two programs share this key. Give each its own key first.</b>
          <ul>{a.agents.map((x) => <li key={x.name}><code>{x.name}</code>: {x.actions.join(", ")}, {things(x.calls, "call")}</li>)}</ul></div>}
      </section>

      <section id="proposal">
        <h2>The proposal</h2>
        {a.proposal.length ? <>
          <p>Made from the first 60 days, 16 September to 14 November 2026. {a.search === "exact" ? "Exact search" : "Greedy search"}: {things(a.tried, "combination")} tried for the least unused power.</p>
          <div className="scroll"><table>
            <thead><tr><th>Permission</th><th>Where</th><th className="num">Calls</th><th className="num">Days seen</th><th>How sure</th></tr></thead>
            <tbody>{a.proposal.map((l) => (
              <tr key={`${l.action}${l.resources[0]}`}>
                <td><code>{l.action}</code></td>
                <td><Names grant={l} />
                  {l.kind !== "one" && l.kind !== "list" && <p className="small">{l.adds.length ? `Adds ${things(l.adds.length, "thing")} it never used: ${l.adds.slice(0, 5).join(", ")}` : "Adds nothing that exists today."} New names {l.kind === "all" ? "everywhere" : "in it"} are allowed too.</p>}
                  <details><summary>Example: {l.operation}</summary><Operation text={l.example} />{l.each.length > 1 && l.each.length <= 14 && <p className="small">{l.each.map((e) => `${e.resource}: ${count(e.calls)}`).join(" · ")}</p>}</details></td>
                <td className="num">{count(l.calls)}</td><td className="num">{l.sure.days}</td>
                <td><span className={`sure ${l.sure.level}`}>{l.sure.level === "sure" ? "seen often" : l.sure.level === "once" ? "seen once" : "too rare"}</span><p className="small">{l.kind === "list" && l.sure.level === "sure" ? `The least seen name on ${l.sure.days} of 60 days.` : l.sure.why}</p></td>
              </tr>))}</tbody>
          </table></div></> : <p>{a.calls ? "No call in the first 60 days, so there is nothing to propose from them." : "Nobody used this key. There is nothing to propose: revoke it."}</p>}
        {k.answers.added.length + k.answers.keep.length + k.answers.prefixes.length + k.answers.leave.length > 0 && <div className="note good"><b>With the answers of the owner, the token gets:</b>
          <ul>{k.grants.map((g) => <li key={g.action + g.resources[0]}><code>{g.action}</code> <Names grant={g} /></li>)}</ul>{!k.grants.length && <p>Nothing at all.</p>}</div>}
      </section>

      {a.calls > 0 && <section id="later">
        <h2>Tested on later history</h2>
        <p>The proposal had not seen the next 30 days, 15 November to 14 December. Of {things(a.later.calls, "call")} it would refuse <b>{a.later.refused}</b>.</p>
        {a.later.examples.slice(0, 1).map((e) => <details key={e.at} open={a.later.refused === 1}><summary>{day(e.at)}: {e.operation}, refused for {text(e.pairs[0]!)}</summary><Operation text={e.document} /></details>)}
        {a.questions.map((q) => (
          <div className="note ask" key={q.id}>
            <b>{q.why}</b>
            <p>{q.pairs.slice(0, 4).map(text).join("; ")}{q.pairs.length > 4 ? ` and ${q.pairs.length - 4} more` : ""}</p>
            {!fixed && <div className="row"><Act run={act("answer", { keep: q.id })}>Keep it</Act><Act run={act("answer", { leave: q.id })}>Leave it out</Act></div>}
            {!k.open.includes(q.id) && <p className="small">Answer: {k.answers.keep.includes(q.id) ? "keep it" : "leave it out"}.</p>}
          </div>))}
      </section>}

      {a.offers.length > 0 && <section id="offer">
        <h2>Names that are new each time</h2>
        {a.offers.map((o) => { const beginning = o.grant.resources[0]!, taken = k.answers.prefixes.includes(beginning); return (
          <div className="note ask" key={o.grant.action}>
            <b><code>{o.grant.action}</code>: {things(o.covers, "name")} start with <code>{beginning}</code></b>
            <p>What it adds: {o.adds.length ? o.adds.join(", ") : "nothing that exists today"}, and every new name with this beginning. Not in it: {o.notIn.join(", ")}.</p>
            {taken && <p className="small">Allowed.</p>}
          </div>); })}
        {!fixed && [...new Set(a.offers.map((o) => o.grant.resources[0]!))].filter((b) => !k.answers.prefixes.includes(b)).map((b) =>
          <Act key={b} id="allow-prefix" main run={act("answer", { prefix: b })}>Allow names that start with {b.slice(b.lastIndexOf("/") + 1)}</Act>)}
      </section>}

      {a.advice !== "revoke" && <section id="live">
        <h2>Live calls</h2>
        {k.state === "can do everything" && <>
          <p>The new token decides next to the old key and refuses nothing.{k.runsLive ? "" : " This job is too rare to run while you watch."}</p>
          <Act main id="watch" run={act("watch")}>Watch live calls</Act>
        </>}
        {(k.state === "watching" || k.state === "went back") && <>
          <div className="meters">
            <div><span className="big">{Math.floor(k.watching.ms / 1000)} <small>of {k.watching.needMs / 1000} seconds watched</small></span><progress max={k.watching.needMs} value={Math.min(k.watching.ms, k.watching.needMs)} aria-label="Time watched" /></div>
            <div><span className="big">{k.watching.calls} <small>of {k.watching.needCalls} calls watched</small></span><progress max={k.watching.needCalls} value={Math.min(k.watching.calls, k.watching.needCalls)} aria-label="Calls watched" /></div>
            <div><span className={k.watching.wouldRefuse ? "big bad" : "big"}>{k.watching.wouldRefuse} <small>would be refused</small></span></div>
          </div>
          {k.watching.examples[0] && <div className="note ask"><b>At {clock(k.watching.examples[0].at)} the new token would have refused {k.watching.examples[0].pairs.map(text).join(", ")}.</b> The old key let it through.
            <Operation text={k.watching.examples[0].document} /></div>}
        </>}
        {live && <><Gateways counts={overview.counts} /><Reports overview={overview} refresh={refresh} /></>}
        {!live && k.state !== "can do everything" && k.state !== "revoked" && <p><Act run={async () => { await call("/api/live", {}); await refresh(); }}>Watch live calls</Act> <span className="small">The callers run only while somebody watches.</span></p>}
        {k.state !== "revoked" && callers.map(([agent, c]) => <p className="small" key={agent}>The pipeline <code>{agent}</code> itself: {things(c.calls, "call")}, <b>{c.failed} failed</b>, sends its {c.via ?? "key"} now.</p>)}

        {(k.state === "watching" || k.state === "went back") && <div className="switch">
          <Act main id="narrow" disabled={k.whyNot.length > 0} run={act("narrow")}>Narrow it now</Act>
          {k.whyNot.length > 0 ? <ul className="why">{k.whyNot.map((w) => <li key={w}>{w}</li>)}</ul> : <p>{k.watching.calls ? "Reports are complete and nothing would be refused." : "Reports are complete and the owner has answered. This job did not run while you watched."}</p>}
        </div>}
        {k.state === "narrowed" && <div className="note good"><b>Narrowed.</b> Key and token can do only what is granted. The first refusal nobody expected puts it back by itself, except for deleting, routing, inviting, keys and the audit log: those stay refused until you decide.
          <p><Act id="by-hand" run={act("watch")}>Give the old rights back</Act></p></div>}
        {name === "nightly-sync" && (k.state === "narrowed" || k.state === "watching") && !overview.jobChanged &&
          <p><Act id="change-job" run={async () => { await call("/api/job", {}); await refresh(); }}>The owner changes the job</Act> <span className="small">It then publishes a third thing, to production.</span></p>}
        {back && <WentBack event={back} />}
        {k.state === "went back" && <Act id="add-refused" run={act("answer", { addRefused: true })}>Allow what was refused and watch again</Act>}
      </section>}

      <Leak key={name} k={k} done={() => Promise.all([reload(), refresh()])} />
      <Traces name={name} live={live} />
    </article>
  );
}

function Reports({ overview, refresh }: { overview: Overview; refresh: () => Promise<void> }) {
  const stopped = overview.counts.find((c) => c.gateway === "B")?.paused ?? false, lost = overview.events.find((e) => e.kind === "reports lost");
  const set = (paused: boolean) => async () => { await call("/api/gateways/B/reports", { paused }); await refresh(); };
  return (
    <div className="row">
      {stopped ? <Act id="reports" run={set(false)}>Start reports from gateway B</Act> : <Act id="reports" run={set(true)}>Stop reports from gateway B</Act>}
      <span className="small">{stopped ? "It goes on deciding and keeps its last 200 calls." : "This stops reports for your organisation only."}</span>
      {lost && <p className="note bad wide">Gateway {lost.detail.gateway} lost its reports {lost.detail.to ? `of calls ${lost.detail.from} to ${lost.detail.to}` : `from call ${lost.detail.from} on, because it started again`}, at {clock(lost.at)}. The watching time started again from zero.</p>}
    </div>
  );
}

function WentBack({ event: { detail: d } }: { event: AppEvent }) {
  const refusals = d.refusals as Refused[], parts = d.parts as { resource: string; version: number; changedAt: number }[];
  return (
    <div className="note bad" id="went-back">
      <b>One call failed at {clock(d.refusedAt)}. The key went back to watching by itself.</b>
      <p className="big">{d.backAt - d.refusedAt} ms <small>from the refusal to the old rights{d.everywhereAt ? `, ${d.everywhereAt - d.refusedAt} ms until both gateways had them` : ""}</small></p>
      <Operation text={d.document} marked={refusals.flatMap((r) => (r.line ? [r.line] : []))} note="not allowed" />
      <p>The whole operation was refused before anything was written:</p>
      <ul>{parts.map((p) => <li key={p.resource}><code>{p.resource}</code> was still version {p.version}, last changed {p.changedAt < d.refusedAt - 86_400_000 ? "before today" : `${((d.refusedAt - p.changedAt) / 1000).toFixed(1)} seconds before this call`}</li>)}</ul>
    </div>
  );
}

const WORKED = { yes: "worked", no: "refused", partly: "partly worked" };
function Leak({ k, done }: { k: KeyDetail; done: () => Promise<unknown> }) {
  const [results, setResults] = useState<AttackResult[] | null>(null), [revoked, setRevoked] = useState<{ gateway: string; ms: number | null; workedBefore: number }[] | null>(null);
  const opened = results?.filter((r) => r.narrowed.opened) ?? [];
  return (
    <section id="leak">
      <h2>If this key leaks</h2>
      <p>Eight attacks, each sent twice as a real request: with the old key and with the narrowed token. Each runs on its own copy of the platform.</p>
      {k.state !== "revoked" && <Act id="attack" run={async () => setResults((await call<{ results: AttackResult[] }>(`/api/keys/${k.name}/attacks`, {})).results)}>Leak the key</Act>}
      {results && <><div className="scroll"><table>
        <thead><tr><th>Attack</th><th>Old key</th><th>Narrowed token</th></tr></thead>
        <tbody>{results.map((r) => <tr key={r.name}><td>{r.name}</td>{[r.oldKey, r.narrowed].map((t, i) => <td key={i}><b className={`worked ${t.worked}`}>{WORKED[t.worked]}</b><p className="small">{t.answer}</p></td>)}</tr>)}</tbody>
      </table></div>
        <p>Worked with the old key: <b>{results.filter((r) => r.oldKey.worked !== "no").length} of 8</b>. With the narrowed token: <b>{results.filter((r) => r.narrowed.worked !== "no").length} of 8</b>.{results.some((r) => r.narrowed.worked !== "no") ? " What the pipeline itself must do, a thief can do too." : ""}</p>
        {opened.length > 0 && <p className="note ask"><b>The price of going back by itself.</b> {opened.map((r) => r.name).join(" and ")} {opened.length === 1 ? "looks" : "look"} like a job that changed, so the key went back to its old rights. The stolen token ended with that, but a stolen key would be wide again until you revoke it. Deleting, routing, inviting, keys and the audit log never open a key.</p>}</>}
      {k.state !== "revoked" ? <p className="revoke"><Act danger id="revoke" run={async () => { setRevoked((await call<{ gateways: typeof revoked }>(`/api/keys/${k.name}/revoke`, {})).gateways); await done(); }}>Revoke</Act> <span className="small">Ends the key and its tokens at both gateways.</span></p> : null}
      {revoked && <ul>{revoked.map((r) => <li key={r.gateway}>Gateway {r.gateway}: first refusal <b>{r.ms === null ? "not within 10 seconds" : `after ${r.ms} ms`}</b>. The key had worked there {things(r.workedBefore, "time")} in the moments before.</li>)}</ul>}
    </section>
  );
}

function Traces({ name, live }: { name: string; live: boolean }) {
  const { data } = usePolled<TraceView[]>("/api/traces", live ? 2000 : 15_000), mine = (data ?? []).filter((t) => t.about.key === name).slice(0, 4);
  if (!mine.length) return null;
  return (
    <section id="traces">
      <h2>The last calls, step by step</h2>
      <div className="scroll"><table>
        <thead><tr><th>Call</th><th>Gateway</th><th>Steps, in ms</th><th className="num">Total</th></tr></thead>
        <tbody>{mine.map((t) => <tr key={t.id}><td>{String(t.about.operation)}<p className="small">{clock(t.at)}, by {String(t.about.via)}</p></td><td>{String(t.about.gateway)}</td>
          <td>{t.spans.filter((s) => s.name !== "call").map((s) => <span className="span" key={s.name + s.from}>{s.name} <b>{s.ms.toFixed(2)}</b></span>)}</td><td className="num">{t.ms.toFixed(1)}</td></tr>)}</tbody>
      </table></div>
    </section>
  );
}
